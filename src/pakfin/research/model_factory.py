"""Provider-neutral, credential-safe chat model construction."""

from __future__ import annotations

from langchain.chat_models import init_chat_model

from pakfin.config import Settings, get_settings


def create_chat_model(*, settings: Settings | None = None) -> object:
    """Create a configured LangChain chat model without exposing credentials.

    The provider integration remains selected by configuration. Credentials are
    passed directly to LangChain and never added to prompts or error messages.
    """
    configured = settings if settings is not None else get_settings()
    model = configured.chat_model
    provider = configured.chat_model_provider
    secret = configured.llm_api_key
    if not model:
        raise ValueError("Chat model is not configured.")
    if not provider:
        raise ValueError("Chat model provider is not configured.")
    if secret is None or not secret.get_secret_value():
        raise ValueError("Chat model API key is not configured.")

    credential = secret.get_secret_value()
    try:
        return init_chat_model(
            model=model,
            model_provider=provider,
            api_key=credential,
        )
    except Exception as exc:
        message = str(exc).replace(credential, "[REDACTED]")
        raise ValueError(message or "Chat model initialization failed.") from None
