"""Local MCP gateway for one approved scientific study."""

import asyncio
import hashlib
import json
import os
import stat
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import asdict, dataclass
from functools import partial
from uuid import uuid4

from .backend import BackendFactory, Budget, Usage
from .connection import connect
from .policy import SOURCE_REFERENCE, AgentFailure, StudyPolicy
from .providers import (
    KEY_NAMES,
    OLLAMA_NO_AUTH,
    configured_keys,
    provider_backend,
    provider_endpoint,
)
from .session import bind_study, describe_transfer

MANUAL = "Continue manually in your regular Codex session with the study ID and question."
CONSENT_REQUIRED = "Approve this Gateway profile in a local terminal with mcp approve."
FALLBACK_STATUSES = {"budget_exceeded", "credit_balance_exhausted", "billing_blocked",
                     "rate_limited", "timeout", "provider_error"}


def digest(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest().encode()


def profile_digest(config, options):
    record = {
        "version": 1,
        "connection": {
            "mode": config.mode, "command": str(config.command), "args": config.args,
            "reset_pyinstaller": config.reset_pyinstaller,
        },
        "study": options.study_id,
        "provider": options.provider,
        "endpoint": provider_endpoint(options),
        "model": options.model,
        "notes": options.notes,
        "live": options.live,
        "request_budget": options.request_budget,
        "token_budget": options.token_budget,
        "timeout": options.timeout,
        "manual_fallback": options.manual_fallback,
    }
    if options.provider == "ollama":
        record["ollama_auth"] = options.ollama_auth
    return digest(record)


def receipt(profile, workspace, context):
    evidence = {key: value for key, value in context.items() if key != "study_handle"}
    return b" ".join((b"scpy-gateway-v1", profile, digest([workspace, evidence]))) + b"\n"


def read_receipt(path):
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise ValueError
            if os.name == "posix" and (info.st_uid != os.getuid() or info.st_mode & 0o077):
                raise ValueError
            value = stream.read(160)
        name, profile, evidence = value.removesuffix(b"\n").split(b" ")
        if name != b"scpy-gateway-v1" or not value.endswith(b"\n") or len(profile) != 64 or len(evidence) != 64:
            raise ValueError
        int(profile, 16)
        int(evidence, 16)
        return value
    except (OSError, ValueError):
        raise AgentFailure("consent_required", CONSENT_REQUIRED) from None


async def approve(config, options, *, read, echo, connector=connect):
    try:
        async with connector(config, gateway_child=True) as mcp:
            target, title, workspace = await bind_study(mcp, config.mode, options, read=read, echo=echo)
            policy = StudyPolicy(mcp, target, notes=options.notes, live=options.live)
            context = await policy.verify()
            describe_transfer(options, target, title, echo)
            echo(f"Each task has a {options.timeout} second timeout. Keep the consent file private.")
            if read("Type SEND to approve this Gateway profile: ") != "SEND":
                raise AgentFailure("consent_required", "No provider request was authorized.")
            await policy.verify()
            approved = receipt(profile_digest(config, options), workspace, context)
    except (AgentFailure, EOFError, ImportError):
        raise
    except Exception:  # noqa: BLE001 - Approval must not print private launcher paths or study data.
        raise AgentFailure("mcp_error", "The local scientific connection could not be established.") from None
    try:
        fd = os.open(options.consent_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(approved)
    except OSError:
        raise AgentFailure("consent_required", "Choose a new consent file in your private local directory.") from None
    echo("Gateway approval saved. You can now configure the MCP client.")


@dataclass(frozen=True)
class DelegationResult:
    status: str
    request_id: str
    answer: str | None
    sources: list[str]
    context_revision: int | None
    source_revisions: dict[str, str]
    limitations: list[str]
    manual_fallback: str | None
    usage: dict[str, object]


class Delegation:
    def __init__(self, options, make_backend: BackendFactory):
        self.options = options
        self.make_backend = make_backend
        self.policy = None
        self.key = None
        self.failure = None
        self.active = False
        self.usage = Usage()

    def result(self, request_id, usage, *, answer=None, failure=None, context=None):
        limitations = ["Read-only scientific guidance. Findings and proposals require independent validation."]
        sources = []
        source_revisions = {}
        revision = None
        if answer is not None:
            sources = sorted(set(SOURCE_REFERENCE.findall(answer.text)) & self.policy.sources)
            if type(context.get("context_revision")) is int:
                revision = context["context_revision"]
            for kind, field in (("notes", "notes_revision"), ("cell", "live_revision")):
                version = context.get(field)
                if isinstance(version, str) and any(source.startswith(kind + ":") for source in sources):
                    source_revisions[kind] = digest(version).decode("ascii")
            if not sources:
                limitations.append("The answer cites no verified study evidence. Treat it as general guidance.")
        if failure is not None:
            limitations.append(str(failure))
        fallback = failure and self.options.manual_fallback and failure.code in FALLBACK_STATUSES
        return DelegationResult(
            status=failure.code if failure else "ok",
            request_id=request_id,
            answer=answer.text if answer else None,
            sources=sources,
            context_revision=revision,
            source_revisions=source_revisions,
            limitations=limitations,
            manual_fallback=MANUAL if fallback else None,
            usage={
                "provider": self.options.provider,
                "model": self.options.model,
                "task": {**asdict(usage), "total_tokens": usage.tokens},
                "session": {**asdict(self.usage), "total_tokens": self.usage.tokens},
            },
        )

    async def run(self, question):
        request_id = uuid4().hex
        usage = Usage()
        if self.failure:
            return self.result(request_id, usage, failure=self.failure)
        if self.active:
            return self.result(request_id, usage, failure=AgentFailure("busy", "A scientific task is already running."))
        if not question.strip() or len(question.encode("utf-8", errors="surrogatepass")) > 8192:
            return self.result(request_id, usage, failure=AgentFailure(
                "invalid_question", "Provide a non-empty question of at most 8192 UTF-8 bytes.",
            ))
        remaining = Budget(self.options.request_budget - self.usage.requests,
                           self.options.token_budget - self.usage.tokens)
        if remaining.requests <= 0 or remaining.tokens <= 0:
            return self.result(request_id, usage, failure=AgentFailure("budget_exceeded", "The Gateway session budget was reached."))
        self.active = True
        answer = failure = context = None
        try:
            async with asyncio.timeout(self.options.timeout):
                await self.policy.verify()
                async with self.make_backend(self.options.provider, self.options.model, self.key) as backend:
                    answer = await backend.run(question, self.policy, usage, remaining)
                context = await self.policy.verify()
                self.policy.reject_tool_dump(answer.text)
        except TimeoutError:
            failure = AgentFailure("timeout", "The local task timeout was reached.")
        except AgentFailure as error:
            failure = error
            if error.code in {"consent_required", "permission_revoked", "study_changed", "mcp_error",
                              "credit_balance_exhausted", "billing_blocked"}:
                self.failure = error
        except Exception:  # noqa: BLE001 - SDK errors can include the request payload.
            failure = AgentFailure("provider_error", "The scientific task could not be completed.")
        finally:
            self.usage.requests += usage.requests
            self.usage.input_tokens += usage.input_tokens
            self.usage.output_tokens += usage.output_tokens
            self.usage.unallocated_tokens += usage.unallocated_tokens
            self.usage.incomplete |= usage.incomplete
            self.active = False
        return self.result(request_id, usage, answer=answer if not failure else None, failure=failure, context=context)


def build_gateway(config, options, *, connector=connect, make_backend=None):
    from mcp.server.fastmcp import Context, FastMCP
    from mcp.types import ToolAnnotations
    from pydantic import StrictStr

    if make_backend is None:
        make_backend = (partial(provider_backend, base_url=provider_endpoint(options))
                        if options.provider == "ollama" else provider_backend)

    @asynccontextmanager
    async def lifespan(_server):
        delegation = Delegation(options, make_backend)
        async with AsyncExitStack() as stack:
            try:
                approved = read_receipt(options.consent_file)
                profile = profile_digest(config, options)
                if approved.split(b" ")[1] != profile:
                    raise AgentFailure("consent_required", "The Gateway profile changed. " + CONSENT_REQUIRED)

                def authorize():
                    try:
                        current = read_receipt(options.consent_file)
                    except AgentFailure:
                        current = None
                    if current != approved:
                        raise AgentFailure("permission_revoked", "Local Gateway approval was revoked. " + CONSENT_REQUIRED)

                async with asyncio.timeout(options.timeout):
                    mcp = await stack.enter_async_context(connector(config, gateway_child=True))
                    target, _, workspace = await bind_study(mcp, config.mode, options, read=None, echo=None)
                    keys = configured_keys()
                    key = (OLLAMA_NO_AUTH if options.provider == "ollama" and not options.ollama_auth
                           else keys[options.provider])
                    policy = StudyPolicy(mcp, target, notes=options.notes, live=options.live,
                                         secrets=keys.values(), authorize=authorize, summarize_only=True)
                    context = await policy.verify()
                    if receipt(profile, workspace, context) != approved:
                        raise AgentFailure("consent_required", "The study or profile changed. " + CONSENT_REQUIRED)
                    if not key:
                        raise AgentFailure("authentication_failed", f"Set {KEY_NAMES[options.provider]} in the Gateway process.")
                    if options.provider == "ollama" and options.ollama_auth and key in (keys["openai"], keys["mistral"]):
                        raise AgentFailure("authentication_failed", "Use a credential dedicated to the Ollama endpoint.")
                    delegation.key = key
                    delegation.policy = policy
            except AgentFailure as error:
                delegation.failure = error
            except Exception:  # noqa: BLE001 - Local transport errors can include private launcher paths.
                delegation.failure = AgentFailure("mcp_error", "The local scientific connection could not be established.")
            if delegation.failure:
                await stack.aclose()
            yield delegation

    server = FastMCP("SpectroChemPy Scientific Gateway", lifespan=lifespan)

    description = ("Ask the approved Ollama server about one scientific study." if options.provider == "ollama"
                   else "Ask the locally approved scientific agent about one study. This can consume API credits.")

    @server.tool(description=description, annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                            idempotentHint=False, openWorldHint=True), structured_output=True)
    async def delegate_analysis(question: StrictStr, ctx: Context) -> DelegationResult:
        return await ctx.request_context.lifespan_context.run(question)

    return server
