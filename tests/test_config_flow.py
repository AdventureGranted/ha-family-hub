"""Tests for adding the hub and re-authenticating."""

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.family_hub.const import CONF_KEY, CONF_URL, DOMAIN

from .fixtures import KEY, STATE, URL

GET_URL = f"{URL}/api/integration"
USER_INPUT = {CONF_URL: URL, CONF_KEY: KEY}


async def start(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


def make_entry(unique_id="house-1"):
    return MockConfigEntry(
        domain=DOMAIN,
        unique_id=unique_id,
        title="The Parkers",
        data={CONF_URL: URL, CONF_KEY: "fh_old_key"},
    )


async def test_good_address_and_key_create_an_entry(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, json={"data": STATE})
    result = await start(hass)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "The Parkers"
    assert result["data"] == {CONF_URL: URL, CONF_KEY: KEY}
    assert result["result"].unique_id == "house-1"


async def test_address_is_stored_normalized(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, json={"data": STATE})
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: f"{URL}/", CONF_KEY: KEY}
    )
    assert result["data"][CONF_URL] == URL


async def test_rejected_key_shows_invalid_auth(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, status=401)
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_timeout_shows_cannot_connect(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, exc=TimeoutError)
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_surprise_shows_unknown(hass, aioclient_mock, monkeypatch):
    async def boom(self):
        raise RuntimeError("nope")

    monkeypatch.setattr("custom_components.family_hub.api.FamilyHubClient.state", boom)
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["errors"] == {"base": "unknown"}


async def test_same_hub_twice_aborts(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, json={"data": STATE})
    make_entry().add_to_hass(hass)
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_updates_the_key(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, json={"data": STATE})
    entry = make_entry()
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_KEY: KEY})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data == {CONF_URL: URL, CONF_KEY: KEY}
    await hass.async_block_till_done()


async def test_reauth_with_bad_key_stays_on_form(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, status=401)
    entry = make_entry()
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_KEY: KEY})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_reauth_against_a_different_hub_aborts(hass, aioclient_mock):
    aioclient_mock.get(GET_URL, json={"data": STATE})
    entry = make_entry(unique_id="house-2")
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_KEY: KEY})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_hub"
    assert entry.data[CONF_KEY] == "fh_old_key"


async def test_a_refusal_shows_not_a_hub_without_a_traceback(hass, aioclient_mock, caplog):
    aioclient_mock.get(GET_URL, status=404, text="<html>", headers={"Content-Type": "text/html"})
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "not_a_hub"}
    assert "Traceback" not in caplog.text


async def test_adding_the_same_hub_at_a_new_address_updates_the_entry(hass, aioclient_mock):
    aioclient_mock.get("http://hub.example:3000/api/integration", json={"data": STATE})
    entry = make_entry()
    entry.add_to_hass(hass)
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: "hub.example:3000", CONF_KEY: KEY}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data == {CONF_URL: "http://hub.example:3000", CONF_KEY: KEY}
    await hass.async_block_till_done()


def test_key_fields_are_password_fields():
    from homeassistant.helpers.selector import TextSelector

    from custom_components.family_hub.config_flow import KEY_SELECTOR

    assert isinstance(KEY_SELECTOR, TextSelector)
    assert KEY_SELECTOR.config["type"] == "password"
