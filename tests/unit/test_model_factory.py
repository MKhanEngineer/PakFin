"""T025 tests for configured, safe LangChain chat-model construction."""

import importlib

import pytest
from pydantic import SecretStr

from pakfin.config import Settings


def factory_module():
    """Load the planned T032 model factory with a focused failure."""
    return importlib.import_module("pakfin.research.model_factory")


def settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "chat_model": "fixture-chat-model",
        "chat_model_provider": "openai",
        "llm_api_key": "test-model-secret",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_configured_model_uses_provider_neutral_factory_and_passes_secret_explicitly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = factory_module()
    calls: list[dict[str, object]] = []
    sentinel_model = object()

    def fake_init_chat_model(**kwargs: object) -> object:
        calls.append(kwargs)
        return sentinel_model

    monkeypatch.setattr(module, "init_chat_model", fake_init_chat_model)

    model = module.create_chat_model(settings=settings())

    assert model is sentinel_model
    assert len(calls) == 1
    assert calls[0]["model"] == "fixture-chat-model"
    assert calls[0]["model_provider"] == "openai"
    api_key = calls[0]["api_key"]
    assert isinstance(api_key, (str, SecretStr))
    if isinstance(api_key, SecretStr):
        api_key = api_key.get_secret_value()
    assert api_key == "test-model-secret"
    assert "test-model-secret" not in repr(model)


@pytest.mark.parametrize(
    "overrides",
    [
        {"chat_model": None},
        {"chat_model_provider": None},
        {"llm_api_key": None},
    ],
)
def test_missing_required_model_configuration_fails_safely_without_initializing(
    monkeypatch: pytest.MonkeyPatch, overrides: dict[str, object]
) -> None:
    module = factory_module()
    calls: list[dict[str, object]] = []

    def fake_init_chat_model(**kwargs: object) -> object:
        calls.append(kwargs)
        return object()

    monkeypatch.setattr(module, "init_chat_model", fake_init_chat_model)

    with pytest.raises(ValueError, match="model|provider|key|config") as exc_info:
        module.create_chat_model(settings=settings(**overrides))

    assert calls == []
    assert "test-model-secret" not in str(exc_info.value)


def test_invalid_langchain_model_settings_fail_without_leaking_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = factory_module()
    calls: list[dict[str, object]] = []

    def fake_init_chat_model(**kwargs: object) -> object:
        calls.append(kwargs)
        raise ValueError("invalid model configuration")

    monkeypatch.setattr(module, "init_chat_model", fake_init_chat_model)

    with pytest.raises(ValueError, match="invalid model configuration") as exc_info:
        module.create_chat_model(settings=settings())

    assert len(calls) == 1
    assert "test-model-secret" not in str(exc_info.value)
