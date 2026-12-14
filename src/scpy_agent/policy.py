"""Project scientific MCP data into a bounded, single-study view."""

import asyncio
import csv
import hashlib
import json
import re

from .connection import CALL_TIMEOUT

PAGE_BYTES = 16 * 1024
TURN_BYTES = 64 * 1024
SOURCE_BYTES = 128 * 1024
SOURCE_PAGES = 24
EXCERPT_BYTES = 5500
MAX_OFFSET = 1_000_000_000
SOURCE_REFERENCE = re.compile(r"\[(context|source:\d+|step:\d+\.\d+|notes:\d+|cell:\d+)\]")
_CREDENTIAL_KEY = (
    r"""(?:\*{1,2}|__|["'\x60])?[\w-]*(?:api[ _-]?key|(?:access|private)[ _-]?key|token|password|passwd|passphrase"""
    r"""|secret|authorization)(?:\*{1,2}|__|["'\x60])?"""
)
_CREDENTIAL_ASSIGNMENT = (
    rf"(?<![\w-]){_CREDENTIAL_KEY}(?:[ \t]*\])?"
    r"(?:[ \t]*:[ \t]*[A-Za-z_][^=\r\n;]*=|[ \t]*[:=])(?:\*{1,2}|__)?[ \t]*"
)
_SECRET = re.compile(rf"(?i)(?:\bsk-[a-z0-9_-]{{8,}}|(?:\bbearer\s+|{_CREDENTIAL_ASSIGNMENT}"
                     r"""['"]?)[^\s'"\x60,;]+)""")
_QUOTED = r"""(?P<quote>\"\"\"|'''|"|'|\x60)(?:\\[\s\S]|(?!(?P=quote))[^\\])*(?P=quote)"""
_QUOTED_CREDENTIAL = re.compile(
    rf"(?i){_CREDENTIAL_ASSIGNMENT}\s*"
    r"""(?:[rubf]{1,3})?(?:(?P<block>\"\"\"|''')(?:\\[\s\S]|(?!(?P=block))[^\\]|\\(?=\Z))*(?:(?P=block)|\Z)"""
    r"|" + _QUOTED + ")"
)
_AUTH_HEADER = re.compile(
    r"""(?i)(?:\*{1,2}|__|["'\x60])?\bauthorization(?:\*{1,2}|__|["'\x60])?\s*[:=](?:\*{1,2}|__)?\s*"""
    r"""(?:basic|bearer)\s+(?:""" + _QUOTED + r"""|[^\s'"\x60,;]+)"""
)
_CREDENTIAL_URI = re.compile(r"""(?i)\b[a-z][\w+.-]*://[^/\s'"<>@]+@[^\s'"<>]+""")
_PATH_COMPONENT = r"""(?:(?!\.(?:\s|$))[^\r\n\t'"<>|,;:\[\]{}\\/])+"""
_ABSOLUTE_PATH = re.compile(
    r"""(?i)(?:file://|[a-z]:[\\/]|\\\\(?=[\w.-]+[/\\])|(?:\$\{[a-z_]\w*\}|\$[a-z_]\w*|%[a-z_]\w*%)[\\/]|"""
    r"""(?<![\w:)\]}])"""
    r"""(?:(?:~|\.{1,2})/|/(?=[\w.-]+/|(?:Users|home|Volumes|mnt|media|private|var|tmp|etc|opt|srv|root|run)\b)))"""
    rf"(?:{_PATH_COMPONENT}[/\\])*(?:\[path\]|{_PATH_COMPONENT}?\.[\w-]+(?=\.(?:\s|$)|[^\w./\\-]|$)|{_PATH_COMPONENT})"
)
_PATH = re.compile(
    r"\b(?:[\w.-]+[/\\])+[\w-]+\.[a-zA-Z][\w.-]*(?![\w./\\(-])"
)
_WEB_URL = re.compile(r"""(https?://[^\s'"`<>]+)""", re.IGNORECASE)
_MARKDOWN_LINK_TARGET = re.compile(r"\]\([ \t]*(?:<(?P<angle>[^>\n]+)>|(?P<plain>[^)\n]+))\)")
_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_NUMERIC_SERIES = re.compile(rf"(?<![\w.+-])(?=({_NUMBER}(?:[\s,;\[\]()|]+{_NUMBER}){{3}})(?![\w.]))")
_QUOTED_FRAGMENT = re.compile(_QUOTED)
_CODE_FRAGMENT = re.compile(_QUOTED + r"|#[^\n]*|^[ \t]*[!%][^\n]*", re.MULTILINE)
_LITERAL_PATH = re.compile(
    r"(?i)(?:(?:file://|[a-z]:[\\/]|\\\\|(?:~|\.{1,2})?/)[^\n]+"
    r"|(?:workspace|studies|data|datasets|notebooks|results)[/\\][\w ./\\()-]+"
    r"|(?:[\w .()-]+[/\\])+[\w .()-]+\.[\w.-]+"
    r"|[\w .()+-]+\.(?:csv|tsv|txt|spc|spa|srs|jdx|dx|opus|dpt|mat|npy|npz|scp|h5|nc|ipynb|xlsx?|parquet|json|md))"
)
_PLAIN_CELL = re.compile(r"\A[ \t\n]*%%(?:bash|sh|zsh|fish|cmd|powershell|script|writefile)\b", re.IGNORECASE)
_MARKDOWN_CODE = re.compile(
    r"^[ \t]*(?P<fence>`{3,}|~{3,})(?P<language>[^\n]*)\n(?P<block>[\s\S]*?)(?P<close>^[ \t]*(?P=fence)[ \t]*$|\Z)"
    r"|(?P<tick>`+)(?!`)(?P<inline>[^\n]*?)(?P=tick)(?!`)",
    re.MULTILINE,
)
_SHELL_LANGUAGES = {"bash", "cmd", "console", "fish", "powershell", "sh", "shell", "shell-session", "zsh"}
_JSON_STRING = re.compile(r'"(?:[^"\\\n]|\\.)*"')
_MARKDOWN_LINE_PREFIX = re.compile(
    r"^[ \t]*(?:>[ \t]*|(?:[-+*]|\d{1,6}[.)]|#{1,6})[ \t]+)+", re.MULTILINE,
)


class AgentFailure(RuntimeError):
    """A session failure with a public code and a terminal-safe message."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


async def local_call(mcp, name, args):
    try:
        async with asyncio.timeout(CALL_TIMEOUT):
            data = await mcp.direct_call_tool(name, args)
    except Exception:  # noqa: BLE001 - SDK failure details can contain private study data.
        # MCP errors can contain paths, source text or arguments.
        raise AgentFailure("mcp_error", "The local study could not be read. Check its connection and permissions.") from None
    if not isinstance(data, dict):
        raise AgentFailure("mcp_error", "The local server returned an invalid study response.")
    if data.get("scope_error") == "permission_revoked":
        raise AgentFailure("permission_revoked", "Local Assistant access was revoked.")
    if data.get("scope_error") == "study_changed":
        raise AgentFailure("study_changed", "The bound study changed. Start a new session.")
    return data


def index(value: int) -> int:
    if type(value) is not int or not 0 <= value < MAX_OFFSET:
        raise AgentFailure("invalid_tool_arguments", "A study offset is out of range.")
    return value


def next_page(data, key, current):
    offset = data.get(key)
    if offset is not None and index(offset) <= current:
        raise AgentFailure("mcp_error", "The local server did not advance the study page.")
    return offset


def printable_text(value):
    return "".join(c for c in value if c.isprintable() or c in "\n\t")


def redact_credentials(value):
    value = _CREDENTIAL_URI.sub("[redacted]", value)
    value = _QUOTED_CREDENTIAL.sub("[redacted]", value)
    return _SECRET.sub("[redacted]", _AUTH_HEADER.sub("[redacted]", value))


def redact_quoted_path(match):
    fragment = match[0]
    quote = match.group("quote")
    if quote:
        value = fragment[len(quote):-len(quote)]
        if _LITERAL_PATH.fullmatch(value):
            return f"{quote}[path]{quote}"
        parts = _WEB_URL.split(value)
        parts[::2] = [_ABSOLUTE_PATH.sub("[path]", part) for part in parts[::2]]
        return f"{quote}{''.join(parts)}{quote}"
    quoted = _QUOTED_FRAGMENT.sub(redact_quoted_path, fragment)
    return _PATH.sub("[path]", _ABSOLUTE_PATH.sub("[path]", quoted))


def redact_link_target(match):
    target = (match.group("angle") or match.group("plain")).strip()
    return match[0] if target.lower().startswith(("https://", "http://", "#")) else "]([path])"


def redact_paths(text, *, code=False):
    if code and not _PLAIN_CELL.match(text):
        return _CODE_FRAGMENT.sub(redact_quoted_path, text)
    text = _MARKDOWN_LINK_TARGET.sub(redact_link_target, text)
    parts = _WEB_URL.split(text)
    parts[::2] = [
        _PATH.sub("[path]", _ABSOLUTE_PATH.sub("[path]", _QUOTED_FRAGMENT.sub(redact_quoted_path, part)))
        for part in parts[::2]
    ]
    return "".join(parts)


def numeric_series(text):
    return {tuple(re.findall(_NUMBER, match)) for match in _NUMERIC_SERIES.findall(text)}


def multiline_excerpts(text):
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    return {excerpt for excerpt in zip(lines, lines[1:], lines[2:]) if sum(map(len, excerpt)) >= 48}


def numeric_rows(text):
    lines = [line.strip().strip("| ") for line in text.splitlines()]
    rows = (row for delimiter in (",", ";", "\t", "|") for row in csv.reader(lines, delimiter=delimiter, skipinitialspace=True))
    return {frozenset(value.strip() for value in row) for row in rows
            if len(row) >= 2 and any(re.fullmatch(_NUMBER, value.strip()) for value in row)}


class StudyPolicy:
    """Keep the handle local. Only these reads are exposed as model tools."""

    def __init__(self, mcp, target, *, notes=False, live=False, secrets=(), authorize=None, summarize_only=False):
        self.mcp = mcp
        self.handle = target["study_handle"]
        self.study_id = target["study_id"]
        self.notebook = target["notebook"]
        self.study_paths = tuple(target[key] for key in ("study", "notebook", "notes")
                                 if isinstance(target.get(key), str) and target[key])
        self.notes = notes
        self.live = live
        self.secrets = sorted(secrets, key=len, reverse=True)
        self.authorize = authorize
        self.summarize_only = summarize_only
        self.source_path = ""
        self.revisions = None
        self.begin_turn()

    def begin_turn(self):
        self.remaining = TURN_BYTES
        self.sources = set()
        self.pages = set()
        self.evidence = []
        self._text_cache = {}

    def _mask_sensitive(self, value):
        text = printable_text(value) if isinstance(value, str) else ""
        paths = {
            variant for path in (*self.study_paths, self.source_path) if path
            for variant in (path, path.replace("/", "\\"), path.replace("\\", "/"))
        }
        private_values = [(path, "[path]") for path in sorted(paths, key=len, reverse=True)]
        private_values.extend((secret, "[redacted]") for secret in self.secrets)
        private_values.extend(((self.handle, "[local reference]"), (self.study_id, "[local reference]")))
        for private, replacement in private_values:
            private = printable_text(private)
            if private:
                text = text.replace(private, replacement)
        filenames = {printable_text(path).replace("\\", "/").rsplit("/", 1)[-1] for path in paths}
        for source_name in sorted(filenames - {"", ".", ".."}, key=len, reverse=True):
            for quote in ("'", '"', "`"):
                text = text.replace(f"{quote}{source_name}{quote}", f"{quote}[path]{quote}")
            if "." in source_name:
                text = re.sub(rf"(?<![\w.-]){re.escape(source_name)}(?![\w-]|\.[\w-])", "[path]", text)
        return redact_credentials(text)

    def _redact(self, value, *, code=False):
        return redact_paths(self._mask_sensitive(value), code=code)

    def text(self, value, limit, *, markdown=False, truncate=True):
        if markdown and isinstance(value, str):
            value = self._mask_sensitive(value)
            parts = []
            offset = 0
            for match in _MARKDOWN_CODE.finditer(value):
                group = "block" if match.group("block") is not None else "inline"
                start, end = match.span(group)
                parts.append(redact_paths(value[offset:match.start()]))
                parts.append(value[match.start():start])
                language = (match.group("language") or "").strip().lower().partition(" ")[0]
                parts.append(redact_paths(value[start:end], code=language not in _SHELL_LANGUAGES))
                parts.append(value[end:match.end()])
                offset = match.end()
            parts.append(redact_paths(value[offset:]))
            clean = "".join(parts)
        else:
            clean = self._redact(value)
        raw = clean.encode("utf-8")
        if len(raw) > limit:
            if not truncate:
                raise AgentFailure("unshareable_answer", "The model answer exceeded the local output limit.")
            return raw[:limit - 3].decode("utf-8", errors="ignore") + "…"
        return clean

    async def _read(self, name, **args):
        data = await local_call(self.mcp, name, {"study_handle": self.handle, **args})
        if data.get("study_handle") != self.handle or data.get("notebook") != self.notebook:
            raise AgentFailure("study_changed", "The bound notebook changed. Start a new session.")
        if name in {"get_study_context", "read_study_notes"} and data.get("study_id") != self.study_id:
            raise AgentFailure("study_changed", "The bound study changed. Start a new session.")
        return data

    def _live_revision(self, data):
        revision = data.get("revision")
        if data.get("status") != "open" or not isinstance(revision, str) or not revision:
            raise AgentFailure("permission_revoked", "The approved live notebook is no longer available.")
        return revision

    async def verify(self):
        """Revalidate permissions and revisions before any inference or answer."""
        if self.authorize:
            self.authorize()
        flags = {"include_notes_revision": True} if self.notes else {}
        if self.live:
            flags["include_live_revision"] = True
        context = await self._read("get_study_context", **flags)
        if self.authorize:
            self.authorize()
        if context.get("scope_changed") is True:
            raise AgentFailure("study_changed", "The saved study changed while checking the live notebook.")
        if context.get("context_revision") is None:
            raise AgentFailure("mcp_error", "The study has no readable context revision.")
        fingerprint = hashlib.sha256(json.dumps(context, sort_keys=True).encode("utf-8")).digest()
        note_revision = context.get("notes_revision") if self.notes else None
        if self.notes and (not isinstance(note_revision, str) or not note_revision):
            raise AgentFailure("mcp_error", "The notes have no readable revision.")
        live_revision = self._live_revision({"status": context.get("live_status"),
                                             "revision": context.get("live_revision")}) if self.live else None
        current = (fingerprint, note_revision, live_revision)
        if self.revisions is not None and current != self.revisions:
            raise AgentFailure("study_changed", "An approved study revision changed. Start a new session.")
        self.revisions = current
        selection = context.get("selected_source")
        path = selection.get("path") if isinstance(selection, dict) else None
        self.source_path = path if isinstance(path, str) else ""
        return context

    def _page(self, payload, sources):
        size = len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        if size > min(PAGE_BYTES, self.remaining) - 96:
            return {"omitted": "This result exceeds the remaining text budget for the turn."}
        self.remaining -= size
        self.sources.update(sources)
        if self.summarize_only:
            self.evidence.append(payload)
        return payload

    def reject_tool_dump(self, answer):
        """Check summaries for directly reproduced tool payloads and substantial excerpts."""
        decoder = json.JSONDecoder()
        uncited = SOURCE_REFERENCE.sub("", answer)
        forms = [uncited]
        for token in _JSON_STRING.findall(uncited):
            try:
                forms.append(json.loads(token))
            except json.JSONDecodeError:
                continue
        plain = [_MARKDOWN_LINE_PREFIX.sub("", form) for form in forms]
        blocks = {" ".join(form.split()).strip(" \"'\x60") for form in plain}
        for match in _MARKDOWN_CODE.finditer(uncited):
            blocks.add(" ".join((match.group("block") or match.group("inline") or "").split()))
        series = set().union(*(numeric_series(form) for form in forms))
        copied_lines = set().union(*(multiline_excerpts(form) for form in plain))
        rows = set().union(*(numeric_rows(form) for form in plain))
        candidate_records = set()
        for match in re.finditer(r'\{\s*"', answer):
            try:
                candidate, _ = decoder.raw_decode(answer, match.start())
            except (ValueError, RecursionError):
                continue
            if isinstance(candidate, dict):
                if any(all(candidate.get(key) == value and key in candidate for key, value in payload.items())
                       for payload in self.evidence):
                    raise AgentFailure("unshareable_answer", "The model returned a raw scientific tool result.")
                candidate_records.add(frozenset(str(value) for value in candidate.values() if type(value) in (str, int, float)))
        rows.update(candidate_records)
        for payload in self.evidence:
            text = payload.get("text", "")
            plain_text = _MARKDOWN_LINE_PREFIX.sub("", text)
            excerpt = " ".join(plain_text.split())
            if excerpt and any(excerpt in block for block in blocks):
                raise AgentFailure("unshareable_answer", "The model copied evidence instead of summarizing it.")
            if excerpt and len(text.splitlines()) > 1 and repr(text) in answer:
                raise AgentFailure("unshareable_answer", "The model returned a raw scientific tool result.")
            if series and series.intersection(numeric_series(text)):
                raise AgentFailure("unshareable_answer", "The model copied a numeric series from the notebook or notes.")
            if copied_lines and copied_lines.intersection(multiline_excerpts(plain_text)):
                raise AgentFailure("unshareable_answer", "The model copied multiple lines of scientific evidence.")
            if rows and len(rows.intersection(numeric_rows(plain_text))) >= 2:
                raise AgentFailure("unshareable_answer", "The model copied a table of scientific measurements.")
            workflow_steps = {
                " ".join(step["text"].split())
                for guide in payload.get("workflow", ()) for step in guide["steps"] if step["text"]
            } - {""}
            if (workflow_steps and (len(workflow_steps) > 1 or "kernel_state:" in answer)
                    and all(any(step in block for block in blocks) for step in workflow_steps)):
                raise AgentFailure("unshareable_answer", "The model copied the workflow instead of summarizing it.")
            if repr(payload) in answer:
                raise AgentFailure("unshareable_answer", "The model returned a raw scientific tool result.")

    async def study_context(self) -> dict:
        """Read the selected source alias, saved workflow and step references."""
        data = await self.verify()
        workflow = []
        sources = {"context"}
        focus = data.get("focus") or {}
        focused = None
        for guide_index, guide in enumerate(data.get("workflow", [])[:8], start=1):
            steps = []
            for step in (guide.get("active_steps") or [])[:32]:
                number = index(step.get("index")) + 1
                ref = f"step:{guide_index}.{number}"
                steps.append({"source": ref, "text": self.text(step.get("text"), 256)})
                sources.add(ref)
            if guide.get("target") and (guide.get("id"), guide.get("instance")) == (
                focus.get("guide_id"), focus.get("instance"),
            ):
                focused = {"workflow": guide_index, "label": self.text(focus.get("label"), 160)}
            workflow.append({"method": self.text(guide.get("title"), 120), "steps": steps})
        if data.get("selected_source"):
            sources.add("source:1")
        payload = {"source": "context", "selected_source": "source:1" if data.get("selected_source") else None,
                   "workflow": workflow, "focus": focused, "kernel_state": "not inspected"}
        # Retain earlier complete workflows if a study contains unusually dense custom steps.
        while workflow and len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > PAGE_BYTES - 256:
            dropped = workflow.pop()
            sources.difference_update(step["source"] for step in dropped["steps"])
            payload["truncated"] = True
        if focused and focused["workflow"] > len(workflow):
            payload["focus"] = None
        return self._page(payload, sources)

    def _seen_page(self, mark):
        if mark in self.pages:
            return True
        self.pages.add(mark)
        return False

    async def _read_complete_text(self, name, continuation, read_page, *, utf16=False):
        """Redact complete content so an MCP page boundary cannot split a private value."""
        if name in self._text_cache:
            return self._text_cache[name]
        parts = []
        size = offset = 0
        for _ in range(SOURCE_PAGES):
            data = await read_page(offset)
            if data is None and not offset:
                return {"status": "cell_missing"}
            value = data.get("text") if data is not None else None
            if not isinstance(value, str):
                raise AgentFailure("mcp_error", "The local server returned an invalid source page.")
            size += len(value.encode("utf-8", errors="surrogatepass"))
            if size > SOURCE_BYTES:
                break
            parts.append(value)
            following = next_page(data, continuation, offset)
            if following is None:
                result = self._redact("".join(parts), code=utf16 and data.get("type") == "code")
                self._text_cache[name] = result
                return result
            units = len(value.encode("utf-16-le", errors="surrogatepass")) // 2 if utf16 else len(value)
            if following != offset + units:
                raise AgentFailure("mcp_error", "The local server returned noncontiguous source pages.")
            offset = following
        return {"omitted": "This source is too large to redact in the local session."}

    def _excerpt(self, text, offset, continuation, ref):
        if isinstance(text, dict):
            return text
        if offset > len(text):
            raise AgentFailure("invalid_tool_arguments", "The requested offset exceeds the redacted source.")
        page = text[offset:].encode("utf-8")[:EXCERPT_BYTES].decode("utf-8", errors="ignore")
        following = offset + len(page)
        return self._page({"source": ref, "text": page,
                           continuation: following if following < len(text) else None}, {ref})

    async def study_notes(self, offset: int = 0) -> dict:
        """Read an approved saved notes page. Continue with the returned offset."""
        if not self.notes:
            raise AgentFailure("consent_required", "Sharing study notes requires local consent.")
        offset = index(offset)
        context = await self.verify()
        if context.get("notes_omitted") is True:
            return {"omitted": "The saved notes exceed the local MCP read limit."}
        if self._seen_page(("notes", offset)):
            return {"omitted": "This notes page was already requested in this turn."}

        async def read_page(raw_offset):
            data = await self._read("read_study_notes", offset=raw_offset)
            if data.get("notes_revision") != self.revisions[1] or data.get("offset") != raw_offset:
                raise AgentFailure("study_changed", "The notes changed while reading them.")
            return data

        text = await self._read_complete_text("notes", "next_offset", read_page)
        return self._excerpt(text, offset, "next_offset", f"notes:{offset}")

    async def notebook_cells(self, offset: int = 0) -> dict:
        """List approved live cell indices and kinds. Use notebook_cell to read source."""
        if not self.live:
            raise AgentFailure("consent_required", "Sharing live notebook source requires local consent.")
        offset = index(offset)
        await self.verify()
        if self._seen_page(("cells", offset)):
            return {"omitted": "This notebook page was already requested in this turn."}
        data = await self._read("read_open_notebook", offset=offset)
        if self._live_revision(data) != self.revisions[2]:
            raise AgentFailure("study_changed", "The live notebook changed while reading it.")
        cells = []
        for entry in data.get("cells", [])[:5]:
            cell = index(entry.get("index"))
            cells.append({"index": cell, "kind": self.text(entry.get("type"), 24)})
        return self._page({"cells": cells, "unsaved": data.get("dirty") is True,
                           "next_offset": next_page(data, "next_offset", offset)}, set())

    async def notebook_cell(self, cell: int, text_offset: int = 0) -> dict:
        """Read an approved cell source by zero-based index. Continue with next_text_offset."""
        if not self.live:
            raise AgentFailure("consent_required", "Sharing live notebook source requires local consent.")
        cell, text_offset = index(cell), index(text_offset)
        await self.verify()
        if self._seen_page(("cell", cell, text_offset)):
            return {"omitted": "This cell segment was already requested in this turn."}

        async def read_page(raw_offset):
            data = await self._read("read_notebook_cell", cell=cell, text_offset=raw_offset)
            if data.get("status") == "cell_missing":
                return None
            if self._live_revision(data) != self.revisions[2] or data.get("index") != cell:
                raise AgentFailure("study_changed", "The live notebook changed while reading the cell.")
            return data

        text = await self._read_complete_text(("cell", cell), "next_text_offset", read_page, utf16=True)
        return self._excerpt(text, text_offset, "next_text_offset", f"cell:{cell}")
