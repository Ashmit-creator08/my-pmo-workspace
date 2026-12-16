import logging
import sys


def configure_logging(level: str = "INFO") -> None:
    normalized = (level or "INFO").upper()
    root = logging.getLogger()
    if root.handlers:
        root.setLevel(normalized)
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s [%(name)s] %(message)s",
        ),
    )
    root.addHandler(handler)
    root.setLevel(normalized)

    logging.getLogger("uvicorn.access").setLevel(logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
