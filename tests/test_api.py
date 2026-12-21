"""Tests for the hub client."""

import copy
from datetime import date

import pytest
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.family_hub.api import (
    FamilyHubAuthError,
    FamilyHubClient,
    FamilyHubConnectionError,
    FamilyHubRefusedError,
    HubState,
    normalize_url,
)

from .fixtures import KEY, STATE, URL

GET_URL = f"{URL}/api/integration"
PUT_URL = f"{URL}/api/integration/items/brush"
REFUSAL = (
    "That chore can't be ticked now. It isn't due yet, or this time of day isn't one of its times."
)


def make_client(hass):
    return FamilyHubClient(async_get_clientsession(hass), URL, KEY)


async def test_state_parses_the_hub(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, json={"data": STATE})
    state = await make_client(hass).state()
    assert isinstance(state, HubState)
    assert state.household == "The Parkers"
    assert state.revision == 7
    assert len(state.lists) == 3
    brush = state.lists[0].items[0]
    assert brush.part == "MORNING"
    assert brush.parts == ("MORNING", "NIGHT")
    assert brush.done is True
    trash = state.lists[0].items[1]
    assert trash.due_day == date(2027, 1, 2)
    assert state.lists[2].kind == "GROUP"


async def test_state_sends_the_key_as_bearer(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, json={"data": STATE})
    await make_client(hass).state()
    headers = aioclient_mock.mock_calls[0][3]
    assert headers["Authorization"] == f"Bearer {KEY}"


async def test_401_is_auth_error(hass, aioclient_mock):
    aioclient_mock.get(
        GET_URL,
        status=401,
        json={"error": {"code": "UNAUTHORIZED", "message": "Sign in to continue."}},
    )
    with pytest.raises(FamilyHubAuthError):
        await make_client(hass).state()


async def test_html_401_is_auth_error(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, status=401, text="<html>", headers={"Content-Type": "text/html"})
    with pytest.raises(FamilyHubAuthError):
        await make_client(hass).state()


async def test_html_500_is_connection_error(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, status=500, text="<html>", headers={"Content-Type": "text/html"})
    with pytest.raises(FamilyHubConnectionError):
        await make_client(hass).state()


async def test_429_passes_on_the_hubs_words(hass, aioclient_mock):
    words = "Too many requests. Wait a minute."
    aioclient_mock.get(
        GET_URL, status=429, json={"error": {"code": "RATE_LIMITED", "message": words}}
    )
    with pytest.raises(FamilyHubRefusedError) as err:
        await make_client(hass).state()
    assert str(err.value) == words


async def test_429_without_words_has_a_fallback(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, status=429, text="<html>", headers={"Content-Type": "text/html"})
    with pytest.raises(FamilyHubRefusedError) as err:
        await make_client(hass).state()
    assert str(err.value) == "The hub is busy. Try again in a moment."


async def test_timeout_is_connection_error(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, exc=TimeoutError())
    with pytest.raises(FamilyHubConnectionError):
        await make_client(hass).state()


async def test_html_answer_is_connection_error(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, text="<html>hello</html>", headers={"Content-Type": "text/html"})
    with pytest.raises(FamilyHubConnectionError):
        await make_client(hass).state()


async def test_set_done_puts_person_and_done(hass, aioclient_mock):
    aioclient_mock.put(PUT_URL, json={"data": STATE})
    state = await make_client(hass).set_done("alex", "brush", True)
    assert state.revision == 7
    method, url, data, _ = aioclient_mock.mock_calls[0]
    assert method == "PUT"
    assert str(url) == PUT_URL
    assert data == {"personId": "alex", "done": True}


async def test_409_is_refused_with_the_hubs_words(hass, aioclient_mock):
    aioclient_mock.put(
        PUT_URL, status=409, json={"error": {"code": "CONFLICT", "message": REFUSAL}}
    )
    with pytest.raises(FamilyHubRefusedError) as err:
        await make_client(hass).set_done("alex", "brush", True)
    assert str(err.value) == REFUSAL


async def test_key_never_in_exception_text(hass, aioclient_mock):
    client = make_client(hass)
    cases = [
        (401, {"error": {"code": "UNAUTHORIZED", "message": "Sign in to continue."}}),
        (409, {"error": {"code": "CONFLICT", "message": REFUSAL}}),
        (404, {"error": {"code": "NOT_FOUND", "message": "That chore on that list wasn't found."}}),
        (500, {"error": {"code": "SERVER", "message": "Broke."}}),
        (200, {"unexpected": True}),
    ]
    for status, body in cases:
        aioclient_mock.clear_requests()
        aioclient_mock.get(GET_URL, status=status, json=body)
        with pytest.raises(Exception) as err:  # noqa: B017
            await client.state()
        assert KEY not in str(err.value)
        assert KEY not in repr(err.value)
    aioclient_mock.clear_requests()
    aioclient_mock.get(GET_URL, exc=TimeoutError())
    with pytest.raises(FamilyHubConnectionError) as err:
        await client.state()
    assert KEY not in str(err.value) and KEY not in repr(err.value)


def test_normalize_url():
    assert normalize_url("hub.local:3000/") == "http://hub.local:3000"
    assert normalize_url("https://x/") == "https://x"
    assert normalize_url("  http://hub.local:3000 ") == "http://hub.local:3000"


async def test_state_without_unused_fields_still_parses(hass, aioclient_mock):
    body = copy.deepcopy(STATE)
    for lst in body["lists"]:
        for item in lst["items"]:
            del item["overdue"]
    del body["revision"]
    del body["day"]
    aioclient_mock.get(GET_URL, json={"data": body})
    state = await make_client(hass).state()
    assert state.lists[0].items[0].overdue is False
    assert state.revision == 0


async def test_state_missing_a_required_field_is_rejected(hass, aioclient_mock):
    body = copy.deepcopy(STATE)
    del body["lists"][0]["items"][0]["done"]
    aioclient_mock.get(GET_URL, json={"data": body})
    with pytest.raises(FamilyHubConnectionError):
        await make_client(hass).state()
