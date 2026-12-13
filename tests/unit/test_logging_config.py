import io

from pakfin.logging_config import configure_logging


def test_configured_level_and_format_are_applied() -> None:
    stream = io.StringIO()
    logger = configure_logging("DEBUG", stream=stream)

    logger.debug("foundation log message")

    output = stream.getvalue()
    assert "DEBUG" in output
    assert "pakfin" in output
    assert "foundation log message" in output


def test_environment_credentials_are_redacted_from_messages(monkeypatch) -> None:
    secret = "sentinel-financial-secret"
    monkeypatch.setenv("PAKFIN_FINANCIAL_DATA_API_KEY", secret)
    stream = io.StringIO()
    logger = configure_logging("INFO", stream=stream)

    logger.info("Using credential %s", secret)

    output = stream.getvalue()
    assert secret not in output
    assert "[REDACTED]" in output


def test_environment_credentials_are_redacted_from_exception_text(monkeypatch) -> None:
    secret = "sentinel-llm-secret"
    monkeypatch.setenv("PAKFIN_LLM_API_KEY", secret)
    stream = io.StringIO()
    logger = configure_logging("ERROR", stream=stream)

    try:
        raise RuntimeError(f"provider rejected {secret}")
    except RuntimeError:
        logger.exception("Provider request failed")

    output = stream.getvalue()
    assert secret not in output
    assert "[REDACTED]" in output
