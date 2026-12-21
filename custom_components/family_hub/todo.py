"""A to-do list per person (and group), whose items are that person's chores."""

from __future__ import annotations

from homeassistant.components.todo import (
    DOMAIN as TODO_DOMAIN,
)
from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import slugify

from .api import (
    FamilyHubAuthError,
    FamilyHubConnectionError,
    FamilyHubRefusedError,
    HubItem,
    HubList,
)
from .const import DOMAIN
from .coordinator import FamilyHubConfigEntry, FamilyHubCoordinator

PARALLEL_UPDATES = 0


def _unique_id(household_id: str, person_id: str) -> str:
    return f"{household_id}_{person_id}"


def describe_parts(parts: tuple[str, ...]) -> str | None:
    """("MORNING", "NIGHT") -> "Morning and night"; no parts -> None."""
    words = [part.lower() for part in parts]
    if not words:
        return None
    text = words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"
    return text[0].upper() + text[1:]


def _todo_item(item: HubItem) -> TodoItem:
    return TodoItem(
        uid=item.id,
        summary=item.title,
        status=TodoItemStatus.COMPLETED if item.done else TodoItemStatus.NEEDS_ACTION,
        due=item.due_day,
        description=describe_parts(item.parts),
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FamilyHubConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add a list for each person, and keep the set in step with the hub."""
    coordinator = entry.runtime_data
    household_id = coordinator.data.household_id
    known: set[str] = set()

    @callback
    def _sync_people() -> None:
        people = {lst.person_id for lst in coordinator.data.lists}
        new = people - known
        gone = known - people
        if new:
            known.update(new)
            async_add_entities(
                FamilyHubTodoList(coordinator, lst)
                for lst in coordinator.data.lists
                if lst.person_id in new
            )
        if gone:
            known.difference_update(gone)
            registry = er.async_get(hass)
            for person_id in gone:
                entity_id = registry.async_get_entity_id(
                    TODO_DOMAIN, DOMAIN, _unique_id(household_id, person_id)
                )
                if entity_id:
                    registry.async_remove(entity_id)

    # Forget lists of people who left while Home Assistant was off.
    registry = er.async_get(hass)
    current = {_unique_id(household_id, lst.person_id) for lst in coordinator.data.lists}
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if reg_entry.domain == TODO_DOMAIN and reg_entry.unique_id not in current:
            registry.async_remove(reg_entry.entity_id)

    _sync_people()
    entry.async_on_unload(coordinator.async_add_listener(_sync_people))


class FamilyHubTodoList(CoordinatorEntity[FamilyHubCoordinator], TodoListEntity):
    """One person's chores for today."""

    _attr_has_entity_name = False
    _attr_supported_features = TodoListEntityFeature.UPDATE_TODO_ITEM

    def __init__(self, coordinator: FamilyHubCoordinator, hub_list: HubList) -> None:
        super().__init__(coordinator)
        self._person_id = hub_list.person_id
        self._attr_name = hub_list.name
        # Suggest todo.<name>. Home Assistant would otherwise put the device
        # (household) name in front, giving todo.the_parkers_alex.
        self.entity_id = f"{TODO_DOMAIN}.{slugify(hub_list.name) or slugify(hub_list.person_id)}"
        self._attr_unique_id = _unique_id(coordinator.data.household_id, hub_list.person_id)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.config_entry.entry_id)},
            name=coordinator.data.household,
            manufacturer="Family Hub",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def _hub_list(self) -> HubList | None:
        for hub_list in self.coordinator.data.lists:
            if hub_list.person_id == self._person_id:
                return hub_list
        return None

    @property
    def available(self) -> bool:
        return super().available and self._hub_list is not None

    @property
    def todo_items(self) -> list[TodoItem] | None:
        hub_list = self._hub_list
        if hub_list is None:
            return None
        return [_todo_item(item) for item in hub_list.items]

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Tick or untick a chore in the hub. The hub decides the part of the day."""
        hub_list = self._hub_list
        found = next((i for i in hub_list.items if i.id == item.uid), None) if hub_list else None
        if found is None:
            raise HomeAssistantError("That chore is no longer on the list.")
        done = item.status == TodoItemStatus.COMPLETED
        if done == found.done:
            return
        try:
            state = await self.coordinator.client.set_done(self._person_id, found.id, done)
        except FamilyHubRefusedError as err:
            raise HomeAssistantError(str(err)) from err
        except FamilyHubAuthError as err:
            self.coordinator.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError("The hub didn't accept the key.") from err
        except FamilyHubConnectionError as err:
            raise HomeAssistantError("Couldn't reach the hub.") from err
        self.coordinator.async_set_updated_data(state)
