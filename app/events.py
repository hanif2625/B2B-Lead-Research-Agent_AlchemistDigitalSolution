"""Tiny progress-event helper shared by the agent and pipeline (feeds the live timeline)."""
import logging
from typing import Callable

logger = logging.getLogger(__name__)
EventCallback = Callable[[dict], None]


def emit(cb: EventCallback | None, **event) -> None:
    if cb is None:
        return
    try:
        cb(event)
    except Exception:  # noqa: BLE001 - progress reporting must never break the pipeline
        logger.exception("progress callback failed")
