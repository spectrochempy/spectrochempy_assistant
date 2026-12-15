"""Provider adapters with explicit endpoints and no automatic retries."""

import os
import re
from contextlib import asynccontextmanager
from ipaddress import ip_address, ip_network
from urllib.parse import urlsplit

from .backend import UNALLOCATED_TOKENS, PydanticAIBackend
from .policy import AgentFailure

ENDPOINTS = {"openai": "https://api.openai.com/v1", "mistral": "https://api.mistral.ai"}
KEY_NAMES = {"openai": "OPENAI_API_KEY", "mistral": "MISTRAL_API_KEY", "ollama": "OLLAMA_API_KEY"}
OLLAMA_DEFAULT = "http://127.0.0.1:11434/v1"
OLLAMA_NO_AUTH = "ollama-local"
PRIVATE_LAN = tuple(map(ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")))


def ollama_endpoint(value, model, authenticated):
    """Canonicalize an explicit loopback or private-network Ollama endpoint."""
    value = OLLAMA_DEFAULT if value is None else value
    try:
        if not value.isascii() or any(character.isspace() or not character.isprintable() for character in value):
            raise ValueError
        url = urlsplit(value)
        if (url.scheme not in {"http", "https"} or url.username is not None
                or url.path not in {"", "/", "/v1", "/v1/"} or any(marker in value for marker in "?#%\\")
                or url.port == 0):
            raise ValueError
        host = url.hostname
        port = f":{url.port}" if url.port is not None else ""
        parsed_authority = f"[{host}]" if host and ":" in host else host
        if not parsed_authority or url.netloc.lower() != parsed_authority + port:
            raise ValueError
        if host == "localhost":
            loopback = True
        else:
            address = ip_address(host or "")
            loopback = address.is_loopback
            if not loopback and not any(address in network for network in PRIVATE_LAN):
                raise ValueError
            host = f"[{address}]" if address.version == 6 else str(address)
    except ValueError:
        raise ValueError("Use an Ollama HTTP(S) URL with localhost or a private IP, optionally ending in /v1.") from None
    if authenticated and url.scheme == "http" and not loopback:
        raise ValueError("Ollama authentication on a LAN requires HTTPS or a loopback tunnel.")
    if re.search(r"(?:^|[-:/])cloud(?:[-:/]|$)", model, flags=re.IGNORECASE):
        raise ValueError("Choose a local Ollama model without a cloud tag.")
    return f"{url.scheme}://{host}{port}/v1"


def provider_endpoint(options):
    if options.provider == "ollama":
        return ollama_endpoint(options.ollama_url, options.model, options.ollama_auth)
    return ENDPOINTS[options.provider]


def configured_keys():
    return {provider: os.environ.get(variable, "") for provider, variable in KEY_NAMES.items()}


def normalize_usage(measured, tokens, *, input_field="input_tokens", output_field="output_tokens"):
    """Keep the provider total even if its input/output breakdown is incomplete."""
    fields = measured.model_fields_set
    total = getattr(measured, "total_tokens", None) if "total_tokens" in fields else None
    reported_input = getattr(measured, input_field, None) if input_field in fields else None
    reported_output = getattr(measured, output_field, None) if output_field in fields else None
    if reported_input is not None:
        tokens.input_tokens = reported_input
    if reported_output is not None:
        tokens.output_tokens = reported_output
    missing_input = reported_input is None
    missing_output = reported_output is None
    if total is not None and total >= tokens.total_tokens:
        remainder = total - tokens.total_tokens
        if missing_input and not missing_output:
            tokens.input_tokens += remainder
        elif missing_output and not missing_input:
            tokens.output_tokens += remainder
        elif remainder:
            tokens.details[UNALLOCATED_TOKENS] = remainder
    if missing_input or missing_output or (total is not None and total != tokens.total_tokens):
        tokens.unmeasured_requests = 1
    return tokens


def native_model(provider, model, key, http, *, base_url=None):
    if provider == "openai":
        from openai import AsyncOpenAI
        from pydantic_ai.exceptions import ModelAPIError
        from pydantic_ai.models.openai import OpenAIResponsesModel
        from pydantic_ai.providers.openai import OpenAIProvider
        from pydantic_ai.usage import RequestUsage

        class ResponsesWithFailedUsage(OpenAIResponsesModel):
            def _process_response(self, response, model_settings, model_request_parameters):
                try:
                    result = super()._process_response(response, model_settings, model_request_parameters)
                except ModelAPIError as error:
                    # The error prevents Pydantic AI from recording the response's usage.
                    if response.usage is not None:
                        error.scpy_reported_usage = normalize_usage(response.usage, RequestUsage())
                    raise
                if response.usage is not None:
                    normalize_usage(response.usage, result.usage)
                if response.status == "incomplete":
                    result.state = "interrupted"
                return result

        client = AsyncOpenAI(api_key=key, base_url=ENDPOINTS[provider], http_client=http, max_retries=0)
        return ResponsesWithFailedUsage(model, provider=OpenAIProvider(openai_client=client),
                                        settings={"openai_store": False, "openai_transport": "http"})
    if provider == "mistral":
        from pydantic_ai.exceptions import ModelAPIError
        from pydantic_ai.models.mistral import MistralModel
        from pydantic_ai.providers.mistral import MistralProvider
        from pydantic_ai.usage import RequestUsage

        class MistralWithPartialUsage(MistralModel):
            def _process_response(self, response):
                measured = response.usage
                try:
                    result = super()._process_response(response)
                except ModelAPIError as error:
                    if measured is not None:
                        error.scpy_reported_usage = normalize_usage(
                            measured, RequestUsage(), input_field="prompt_tokens", output_field="completion_tokens",
                        )
                    raise
                if measured is not None:
                    normalize_usage(measured, result.usage,
                                    input_field="prompt_tokens", output_field="completion_tokens")
                return result

        return MistralWithPartialUsage(
            model, provider=MistralProvider(api_key=key, base_url=ENDPOINTS[provider], http_client=http),
        )
    if provider == "ollama":
        from openai import AsyncOpenAI
        from openai.types import CompletionUsage
        from pydantic_ai.exceptions import ModelAPIError, ModelConnectionError, ModelTimeoutError
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.ollama import OllamaProvider
        from pydantic_ai.usage import RequestUsage

        class OllamaClient(AsyncOpenAI):
            @property
            def default_headers(self):
                # The OpenAI SDK also loads ambient OPENAI_CUSTOM_HEADERS.
                # Only send standard JSON headers and the separately configured bearer credential.
                return {"Accept": "application/json", "Content-Type": "application/json"}

        class LocalOllamaModel(OpenAIChatModel):
            def _process_response(self, response, **kwargs):
                measured = getattr(response, "usage", None)
                if not isinstance(measured, CompletionUsage):
                    return super()._process_response(response, **kwargs)
                if any(getattr(measured, field, None) is None
                       for field in ("prompt_tokens", "completion_tokens", "total_tokens")):
                    # The chat completion schema requires all three counts. Keep partial usage separately.
                    response = response.model_copy(update={"usage": None})
                try:
                    result = super()._process_response(response, **kwargs)
                except ModelAPIError as error:
                    error.scpy_reported_usage = normalize_usage(
                        measured, RequestUsage(), input_field="prompt_tokens", output_field="completion_tokens",
                    )
                    raise
                normalize_usage(measured, result.usage, input_field="prompt_tokens", output_field="completion_tokens")
                return result

            async def request(self, messages, model_settings, model_request_parameters):
                try:
                    return await super().request(messages, model_settings, model_request_parameters)
                except ModelTimeoutError:
                    raise AgentFailure("timeout", "The Ollama request timed out. No retry was sent.") from None
                except ModelConnectionError:
                    raise AgentFailure(
                        "provider_error",
                        "Could not connect to Ollama. Check the approved server and local network access.",
                    ) from None

        if base_url is None:
            raise ValueError("Approve an Ollama endpoint before inference.")
        client = OllamaClient(
            api_key=key, base_url=base_url, http_client=http, max_retries=0,
            organization="", project="", admin_api_key="",
        )
        return LocalOllamaModel(
            model, provider=OllamaProvider(openai_client=client),
            settings={"extra_body": {"reasoning_effort": "none"}},
        )
    raise ValueError("Choose a supported API provider.")


@asynccontextmanager
async def provider_backend(provider, model, key, *, transport=None, base_url=None):
    """Construct only the approved provider. Tests supply a mock HTTP transport."""
    import httpx2

    if provider == "ollama":
        base_url = ollama_endpoint(base_url, model, key != OLLAMA_NO_AUTH) if base_url is not None else None
    async with httpx2.AsyncClient(transport=transport, follow_redirects=False, trust_env=False,
                                 timeout=165 if provider == "ollama" else 30) as http:
        try:
            backend = PydanticAIBackend(native_model(provider, model, key, http, base_url=base_url))
        except (ValueError, TypeError, OSError, RuntimeError):
            raise AgentFailure("provider_error", "The provider client could not be initialized. Check its configuration.") from None
        try:
            yield backend
        finally:
            backend.reset()
