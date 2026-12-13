"""Small standard-library logging setup with credential redaction."""

import logging
import os
import sys
from collections.abc import Iterable
from typing import TextIO

from pakfin.config import get_settings

_SECRET_ENV_NAMES = ("PAKFIN_LLM_API_KEY", "PAKFIN_FINANCIAL_DATA_API_KEY")
_REDACTED = "[REDACTED]"


class SecretRedactionFilter(logging.Filter):
    """Redact configured credential values from messages and tracebacks."""

    def __init__(self, extra_secrets: Iterable[str] = ()) -> None:
        super().__init__()
        self._extra_secrets = tuple(secret for secret in extra_secrets if secret)

    @staticmethod
    def _redact(value: str, secrets: Iterable[str]) -> str:
        for secret in sorted(set(secrets), key=len, reverse=True):
            if secret:
                value = value.replace(secret, _REDACTED)
        return value

    def filter(self, record: logging.LogRecord) -> bool:
        secrets = [os.environ.get(name, "") for name in _SECRET_ENV_NAMES]
        secrets.extend(self._extra_secrets)
        message = record.getMessage()
        record.msg = self._redact(message, secrets)
        record.args = ()

        if record.exc_info:
            exception_text = logging.Formatter().formatException(record.exc_info)
            record.exc_info = None
            record.exc_text = self._redact(exception_text, secrets)

        if record.stack_info:
            record.stack_info = self._redact(record.stack_info, secrets)
        return True


def configure_logging(
    level: str | None = None,
    *,
    stream: TextIO | None = None,
) -> logging.Logger:
    """Configure and return the ``pakfin`` logger without altering root logging."""

    selected_level = (level or get_settings().log_level).upper()
    numeric_level = getattr(logging, selected_level, None)
    if not isinstance(numeric_level, int):
        raise ValueError(f"Unsupported log level: {selected_level}")

    logger = logging.getLogger("pakfin")
    logger.setLevel(numeric_level)
    logger.propagate = False

    for handler in tuple(logger.handlers):
        if getattr(handler, "_pakfin_owned", False):
            logger.removeHandler(handler)
            handler.close()

    handler = logging.StreamHandler(stream if stream is not None else sys.stderr)
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    handler.addFilter(SecretRedactionFilter())
    handler._pakfin_owned = True  # type: ignore[attr-defined]
    logger.addHandler(handler)
    return logger
