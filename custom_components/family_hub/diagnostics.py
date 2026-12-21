"""Diagnostics: counts only, with no names, titles, ids, key or address."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import CONF_KEY, CONF_URL
from .coordinator import FamilyHubConfigEntry

TO_REDACT = {CONF_URL, CONF_KEY}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: FamilyHubConfigEntry
) -> dict[str, Any]:
    """Return what helps with a bug report, and nothing about the family."""
    state = entry.runtime_data.data
    return {
        "entry": async_redact_data(entry.data, TO_REDACT),
        "revision": state.revision,
        "day": state.day,
        "part": state.part,
        "lists": [
            {
                "kind": lst.kind,
                "items": len(lst.items),
                "done": sum(1 for item in lst.items if item.done),
            }
            for lst in state.lists
        ],
    }
