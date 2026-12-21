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
    result: dict[str, Any] = {
        "entry": async_redact_data(entry.data, TO_REDACT),
        "state": entry.state.value,
    }
    coordinator = getattr(entry, "runtime_data", None)
    if coordinator is None:
        return result
    result["last_update_success"] = coordinator.last_update_success
    error = coordinator.last_exception
    result["last_error"] = type(error).__name__ if error else None
    state = coordinator.data
    if state is not None:
        result.update(
            {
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
        )
    return result
