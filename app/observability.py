"""Privacy-first Rius tracing."""

import os
import logging
from functools import wraps

log = logging.getLogger(__name__)


def initialize():
    """Initialize Rius observability once."""

    from dotenv import load_dotenv
    load_dotenv()

    api_key = os.getenv("RIUS_API_KEY")

    if not api_key or os.getenv("RIUS_DISABLED", "false").lower() in (
        "1", "true", "yes"
    ):
        log.info("Rius observability disabled")
        return

    try:
        import rius

        rius.init(
            api_key=api_key,
            service_name=os.getenv("RIUS_SERVICE_NAME", "lattos"),
            capture_content=False,
            database=os.getenv("RIUS_DATABASE", "false").lower()
            in ("1", "true", "yes"),
        )

        log.info("Rius observability enabled")

    except Exception:
        log.exception("Rius initialization failed")


def trace(name):
    """Trace functions without capturing inputs or outputs."""

    def decorate(fn):
        try:
            import rius

            return rius.observe(
                name=name,
                capture_input=False,
                capture_output=False,
            )(fn)

        except ImportError:
            return fn

    return decorate