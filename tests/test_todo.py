"""Tests for the to-do list per person."""

import copy

import pytest
from homeassistant.components.todo import TodoListEntityFeature
from homeassistant.const import ATTR_SUPPORTED_FEATURES, STATE_UNAVAILABLE
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.family_hub.const import DOMAIN

from .conftest import GET_URL
from .fixtures import URL

REFUSED = (
    "That chore can't be ticked now. It isn't due yet, or this time of day isn't one of its times."
)


def item_url(chore_id):
    return f"{URL}/api/integration/items/{chore_id}"


def alex(state):
    return next(lst for lst in state["lists"] if lst["personId"] == "alex")


def puts(aioclient_mock):
    return [
        (str(url), data)
        for method, url, data, _ in aioclient_mock.mock_calls
        if method.upper() == "PUT"
    ]


async def get_items(hass, entity_id):
    result = await hass.services.async_call(
        "todo", "get_items", {"entity_id": entity_id}, blocking=True, return_response=True
    )
    return result[entity_id]["items"]


async def update_item(hass, entity_id, item, status):
    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": entity_id, "item": item, "status": status},
        blocking=True,
    )


async def refresh(hass, aioclient_mock, entry, state, **kwargs):
    aioclient_mock.clear_requests()
    if state is None:
        aioclient_mock.get(GET_URL, **kwargs)
    else:
        aioclient_mock.get(GET_URL, json={"data": state})
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_lists_appear(hass, setup_hub):
    await setup_hub()
    assert hass.states.get("todo.alex").state == "1"
    assert hass.states.get("todo.sam").state == "0"
    assert hass.states.get("todo.family").state == "1"


async def test_each_list_is_named_after_its_person(hass, setup_hub):
    await setup_hub()
    assert hass.states.get("todo.alex").attributes["friendly_name"] == "Alex"
    assert hass.states.get("todo.sam").attributes["friendly_name"] == "Sam"
    assert hass.states.get("todo.family").attributes["friendly_name"] == "Family"
    assert er.async_get(hass).async_get("todo.alex").unique_id == "house-1_alex"


async def test_lists_have_no_device(hass, setup_hub):
    entry = await setup_hub()
    registry = er.async_get(hass)
    for entity_id in ("todo.alex", "todo.sam", "todo.family"):
        assert registry.async_get(entity_id).device_id is None
    assert dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id) == []


async def test_old_household_device_is_removed_but_lists_stay(hass, entry, setup_hub):
    """Version 0.1.0 put every list on a device named after the household."""
    device_registry = dr.async_get(hass)
    registry = er.async_get(hass)
    device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name="The Parkers",
        manufacturer="Family Hub",
        entry_type=dr.DeviceEntryType.SERVICE,
    )
    for person in ("alex", "sam", "family"):
        registry.async_get_or_create(
            "todo",
            DOMAIN,
            f"house-1_{person}",
            config_entry=entry,
            device_id=device.id,
            suggested_object_id=person,
        )
    registry.async_update_entity("todo.alex", name="Alex's chores")

    await setup_hub()

    assert device_registry.async_get(device.id) is None
    assert dr.async_entries_for_config_entry(device_registry, entry.entry_id) == []
    for entity_id in ("todo.alex", "todo.sam", "todo.family"):
        reg_entry = registry.async_get(entity_id)
        assert reg_entry is not None
        assert reg_entry.device_id is None
    assert registry.async_get("todo.alex").name == "Alex's chores"
    assert hass.states.get("todo.sam").attributes["friendly_name"] == "Sam"


async def test_get_items(hass, setup_hub):
    await setup_hub()
    items = await get_items(hass, "todo.alex")
    assert items == [
        {
            "uid": "brush",
            "summary": "Brush teeth",
            "status": "completed",
            "description": "Morning and night",
        },
        {
            "uid": "trash",
            "summary": "Take out the trash",
            "status": "needs_action",
            "due": "2027-01-02",
        },
    ]


async def test_three_parts_read_as_a_list(hass, setup_hub, state):
    alex(state)["items"][0]["parts"] = ["MORNING", "AFTERNOON", "NIGHT"]
    await setup_hub()
    items = await get_items(hass, "todo.alex")
    assert items[0]["description"] == "Morning, afternoon and night"


async def test_complete_by_name_ticks_in_the_hub(hass, aioclient_mock, setup_hub, state):
    await setup_hub()
    after = copy.deepcopy(state)
    alex(after)["items"][1]["done"] = True
    aioclient_mock.put(item_url("trash"), json={"data": after})

    await update_item(hass, "todo.alex", "Take out the trash", "completed")

    assert puts(aioclient_mock) == [(item_url("trash"), {"personId": "alex", "done": True})]
    assert hass.states.get("todo.alex").state == "0"
    items = await get_items(hass, "todo.alex")
    assert items[1]["status"] == "completed"


async def test_reopen_sends_done_false(hass, aioclient_mock, setup_hub, state):
    await setup_hub()
    after = copy.deepcopy(state)
    alex(after)["items"][0]["done"] = False
    aioclient_mock.put(item_url("brush"), json={"data": after})

    await update_item(hass, "todo.alex", "Brush teeth", "needs_action")

    assert puts(aioclient_mock) == [(item_url("brush"), {"personId": "alex", "done": False})]
    assert hass.states.get("todo.alex").state == "2"


async def test_unchanged_status_sends_nothing(hass, aioclient_mock, setup_hub):
    await setup_hub()
    await update_item(hass, "todo.alex", "Brush teeth", "completed")
    assert puts(aioclient_mock) == []


async def test_refused_tick_is_a_home_assistant_error_with_the_hubs_words(
    hass, aioclient_mock, setup_hub
):
    await setup_hub()
    aioclient_mock.put(item_url("trash"), status=409, json={"error": {"message": REFUSED}})

    with pytest.raises(HomeAssistantError) as err:
        await update_item(hass, "todo.alex", "Take out the trash", "completed")

    assert str(err.value) == REFUSED
    assert hass.states.get("todo.alex").state == "1"


async def test_unreachable_hub_on_tick_is_a_home_assistant_error(hass, aioclient_mock, setup_hub):
    await setup_hub()
    aioclient_mock.put(item_url("trash"), exc=TimeoutError)

    with pytest.raises(HomeAssistantError) as err:
        await update_item(hass, "todo.alex", "Take out the trash", "completed")

    assert str(err.value) == "Couldn't reach the hub."


async def test_same_name_twice_by_uid(hass, aioclient_mock, setup_hub, state):
    alex(state)["items"] = [
        {
            "id": f"cat-{n}",
            "title": "Feed the cat",
            "done": False,
            "part": None,
            "parts": [],
            "dueDay": None,
            "overdue": False,
        }
        for n in (1, 2)
    ]
    await setup_hub()
    after = copy.deepcopy(state)
    alex(after)["items"][1]["done"] = True
    aioclient_mock.put(item_url("cat-2"), json={"data": after})

    await update_item(hass, "todo.alex", "cat-2", "completed")

    assert puts(aioclient_mock) == [(item_url("cat-2"), {"personId": "alex", "done": True})]
    items = await get_items(hass, "todo.alex")
    assert [i["status"] for i in items] == ["needs_action", "completed"]


async def test_new_person_appears_on_refresh(hass, aioclient_mock, setup_hub, state):
    entry = await setup_hub()
    assert hass.states.get("todo.jo") is None
    after = copy.deepcopy(state)
    after["lists"].append({"personId": "jo", "name": "Jo", "kind": "CHILD", "items": []})

    await refresh(hass, aioclient_mock, entry, after)

    assert hass.states.get("todo.jo").state == "0"


async def test_removed_person_is_removed(hass, aioclient_mock, setup_hub, state):
    entry = await setup_hub()
    after = copy.deepcopy(state)
    after["lists"] = [lst for lst in after["lists"] if lst["personId"] != "sam"]

    await refresh(hass, aioclient_mock, entry, after)

    assert hass.states.get("todo.sam") is None
    assert er.async_get(hass).async_get("todo.sam") is None
    assert hass.states.get("todo.alex").state == "1"


async def test_lists_are_unavailable_while_the_hub_is_away(hass, aioclient_mock, setup_hub, state):
    entry = await setup_hub()

    await refresh(hass, aioclient_mock, entry, None, exc=TimeoutError)
    assert hass.states.get("todo.alex").state == STATE_UNAVAILABLE

    await refresh(hass, aioclient_mock, entry, state)
    assert hass.states.get("todo.alex").state == "1"


async def test_create_and_delete_are_not_offered(hass, setup_hub):
    await setup_hub()
    features = hass.states.get("todo.alex").attributes[ATTR_SUPPORTED_FEATURES]
    assert features == TodoListEntityFeature.UPDATE_TODO_ITEM


async def test_person_removed_while_home_assistant_was_off_is_removed(hass, entry, setup_hub):
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "todo", DOMAIN, "house-1_jo", config_entry=entry, suggested_object_id="jo"
    )
    assert registry.async_get("todo.jo") is not None

    await setup_hub()

    assert registry.async_get("todo.jo") is None
    assert hass.states.get("todo.alex").state == "1"


async def test_rejected_key_on_tick_says_so_and_starts_reauth(hass, aioclient_mock, setup_hub):
    entry = await setup_hub()
    aioclient_mock.put(item_url("trash"), status=401)

    with pytest.raises(HomeAssistantError) as err:
        await update_item(hass, "todo.alex", "Take out the trash", "completed")
    await hass.async_block_till_done()

    assert str(err.value) == "The hub didn't accept the key."
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]
    assert flows[0]["context"]["entry_id"] == entry.entry_id
