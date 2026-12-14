"""Native provider adapters with fixed endpoints and no automatic retries."""

from contextlib import asynccontextmanager

from .backend import UNALLOCATED_TOKENS, PydanticAIBackend
from .policy import AgentFailure

ENDPOINTS = {"openai": "https://api.openai.com/v1", "mistral": "https://api.mistral.ai"}
KEY_NAMES = {"openai": "OPENAI_API_KEY", "mistral": "MISTRAL_API_KEY"}


def normalize_mistral_usage(measured, tokens):
    """Keep the provider total even if its input/output breakdown is incomplete."""
    fields = measured.model_fields_set
    total = measured.total_tokens if "total_tokens" in fields else None
    missing_input = "prompt_tokens" not in fields or measured.prompt_tokens is None
    missing_output = "completion_tokens" not in fields or measured.completion_tokens is None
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


def native_model(provider, model, key, http):
    if provider == "openai":
        from openai import AsyncOpenAI
        from pydantic_ai.exceptions import ModelAPIError
        from pydantic_ai.models.openai import OpenAIResponsesModel
        from pydantic_ai.providers.openai import OpenAIProvider

        class ResponsesWithFailedUsage(OpenAIResponsesModel):
            def _process_response(self, response, model_settings, model_request_parameters):
                try:
                    result = super()._process_response(response, model_settings, model_request_parameters)
                except ModelAPIError as error:
                    # The error prevents Pydantic AI from recording the response's usage.
                    if response.usage is not None:
                        error.scpy_reported_usage = self._map_usage(response)
                    raise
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
                        totals = RequestUsage(input_tokens=measured.prompt_tokens or 0,
                                              output_tokens=measured.completion_tokens or 0)
                        error.scpy_reported_usage = normalize_mistral_usage(measured, totals)
                    raise
                if measured is not None:
                    normalize_mistral_usage(measured, result.usage)
                return result

        return MistralWithPartialUsage(
            model, provider=MistralProvider(api_key=key, base_url=ENDPOINTS[provider], http_client=http),
        )
    raise ValueError("Choose a supported API provider.")


@asynccontextmanager
async def provider_backend(provider, model, key, *, transport=None):
    """Construct only the approved provider. Tests supply a mock HTTP transport."""
    import httpx2

    async with httpx2.AsyncClient(transport=transport, follow_redirects=False, trust_env=False, timeout=30) as http:
        try:
            backend = PydanticAIBackend(native_model(provider, model, key, http))
        except (ValueError, TypeError, OSError, RuntimeError):
            raise AgentFailure("provider_error", "The provider client could not be initialized. Check its configuration.") from None
        try:
            yield backend
        finally:
            backend.reset()
