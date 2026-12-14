"""Native provider adapters with fixed endpoints and no automatic retries."""

from contextlib import asynccontextmanager

from .backend import PydanticAIBackend
from .policy import AgentFailure

ENDPOINTS = {"openai": "https://api.openai.com/v1", "mistral": "https://api.mistral.ai"}
KEY_NAMES = {"openai": "OPENAI_API_KEY", "mistral": "MISTRAL_API_KEY"}


def native_model(provider, model, key, http):
    if provider == "openai":
        from openai import AsyncOpenAI
        from pydantic_ai.exceptions import ModelAPIError
        from pydantic_ai.models.openai import OpenAIResponsesModel
        from pydantic_ai.providers.openai import OpenAIProvider

        class ResponsesWithFailedUsage(OpenAIResponsesModel):
            def _process_response(self, response, model_settings, model_request_parameters):
                try:
                    return super()._process_response(response, model_settings, model_request_parameters)
                except ModelAPIError as error:
                    # The error prevents Pydantic AI from recording the response's usage.
                    if response.usage is not None:
                        error.scpy_reported_usage = self._map_usage(response)
                    raise

        client = AsyncOpenAI(api_key=key, base_url=ENDPOINTS[provider], http_client=http, max_retries=0)
        return ResponsesWithFailedUsage(model, provider=OpenAIProvider(openai_client=client),
                                        settings={"openai_store": False, "openai_transport": "http"})
    if provider == "mistral":
        from pydantic_ai.models.mistral import MistralModel
        from pydantic_ai.providers.mistral import MistralProvider

        return MistralModel(model, provider=MistralProvider(api_key=key, base_url=ENDPOINTS[provider], http_client=http))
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
