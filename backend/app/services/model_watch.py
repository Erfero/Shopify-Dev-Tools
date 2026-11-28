"""Keeps the app working when an AI model is retired.

Providers stop their models a few months after release. Every few hours this module reads
OpenRouter's public catalogue and, when a configured model is gone or about to be, replaces it
with the newest equivalent one — same provider first, and never above the price ceiling.
"""
import asyncio
import logging
import time
from datetime import date, timedelta

import httpx

from app.config import FALLBACK_MODEL, MODEL_REPLACEMENTS, settings

logger = logging.getLogger(__name__)

_CATALOG_URL = "https://openrouter.ai/api/v1/models"
_REFRESH_SECONDS = 6 * 3600
_MIN_SECONDS_BETWEEN_REFRESHES = 60
_REPLACE_DAYS_BEFORE = 3     # switch before the model stops, not after
_MIN_REMAINING_DAYS = 30     # do not switch to a model that stops soon too

# Highest price accepted for a replacement, in dollars per million tokens (input, output)
_PRICE_CEILINGS = {"free": (0, 0), "best": (3, 15)}
_DEFAULT_CEILING = (1, 5)

_last_refresh = 0.0


def _expires_within(model: dict, days: int) -> bool:
    expiry = model.get("expiration_date")
    return bool(expiry) and str(expiry)[:10] <= (date.today() + timedelta(days=days)).isoformat()


def _is_usable(model: dict, ceiling: tuple[float, float]) -> bool:
    """A chat model that reads text and images, answers in text, and is not too expensive."""
    model_id, pricing = model["id"], model.get("pricing") or {}
    architecture = model.get("architecture") or {}
    is_free = model_id.endswith(":free")
    if ":" in model_id and not is_free:  # batch and other special variants
        return False
    if is_free != (ceiling == (0, 0)):
        return False
    if not {"text", "image"} <= set(architecture.get("input_modalities") or []):
        return False
    if architecture.get("output_modalities") != ["text"]:
        return False
    if not {"response_format", "tools"} <= set(model.get("supported_parameters") or []):
        return False
    prices = [float(pricing.get(k) or 0) * 1_000_000 for k in ("prompt", "completion")]
    if min(prices) < 0 or (not is_free and not all(prices)):  # routers have no fixed price
        return False
    return prices[0] <= ceiling[0] and prices[1] <= ceiling[1] and not _expires_within(model, _MIN_REMAINING_DAYS)


def find_replacement(model_id: str, catalog: list[dict], ceiling: tuple[float, float]) -> str | None:
    """Return the model to use instead of `model_id`, or None when it can stay."""
    known = {m["id"]: m for m in catalog}
    current = known.get(model_id)
    if current and not _expires_within(current, _REPLACE_DAYS_BEFORE):
        return None

    usable = [m for m in catalog if m["id"] != model_id and _is_usable(m, ceiling)]
    if not usable:
        return None
    # The tested fallback first, then the same provider, then anyone — always the newest
    if any(m["id"] == FALLBACK_MODEL for m in usable):
        return FALLBACK_MODEL
    provider = model_id.split("/")[0]
    return max(usable, key=lambda m: (m["id"].split("/")[0] == provider, m.get("created") or 0))["id"]


async def refresh_models(force: bool = False) -> None:
    """Update the replacements from the live catalogue. Keeps the current ones if it is unreachable."""
    global _last_refresh
    if not force and time.monotonic() - _last_refresh < _MIN_SECONDS_BETWEEN_REFRESHES and _last_refresh:
        return
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(_CATALOG_URL)
        response.raise_for_status()
        catalog = response.json()["data"]
        if not catalog:
            return
        ceiling = _PRICE_CEILINGS.get(settings.ai_preset, _DEFAULT_CEILING)
        for model_id in {settings.configured_text_model, settings.configured_vision_model}:
            replacement = find_replacement(model_id, catalog, ceiling)
            if replacement is None:
                MODEL_REPLACEMENTS.pop(model_id, None)
            elif MODEL_REPLACEMENTS.get(model_id) != replacement:
                MODEL_REPLACEMENTS[model_id] = replacement
                logger.warning("AI model %s is retired or about to be: using %s instead", model_id, replacement)
        _last_refresh = time.monotonic()
    except Exception as e:
        logger.warning("Could not read the AI model catalogue: %s", e)


async def watch_models() -> None:
    while True:
        await refresh_models(force=True)
        await asyncio.sleep(_REFRESH_SECONDS)
