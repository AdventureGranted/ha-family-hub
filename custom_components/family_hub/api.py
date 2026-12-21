"""Client for the Family Hub integration API."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date
from typing import Any

import aiohttp

from .const import TIMEOUT_SECONDS


@dataclass(frozen=True)
class HubItem:
    id: str
    title: str
    done: bool
    part: str | None
    parts: tuple[str, ...]
    due_day: date | None
    overdue: bool


@dataclass(frozen=True)
class HubList:
    person_id: str
    name: str
    kind: str
    items: tuple[HubItem, ...]


@dataclass(frozen=True)
class HubState:
    household_id: str
    household: str
    revision: int
    day: str
    part: str
    lists: tuple[HubList, ...]


class FamilyHubError(Exception):
    """Anything that went wrong talking to the hub."""


class FamilyHubAuthError(FamilyHubError):
    """The hub did not accept the key (401, 403)."""


class FamilyHubConnectionError(FamilyHubError):
    """The hub could not be reached or did not answer like a hub."""


class FamilyHubRefusedError(FamilyHubError):
    """The hub refused the request; str(error) is the hub's own message."""


def normalize_url(url: str) -> str:
    """Strip spaces and a trailing slash, and add http:// when there is no scheme."""
    url = url.strip().rstrip("/")
    if "://" not in url:
        url = f"http://{url}"
    return url


def _parse_state(body: Any) -> HubState:
    try:
        data = body["data"]
        lists = tuple(
            HubList(
                person_id=str(lst["personId"]),
                name=str(lst["name"]),
                kind=str(lst["kind"]),
                items=tuple(
                    HubItem(
                        id=str(item["id"]),
                        title=str(item["title"]),
                        done=bool(item["done"]),
                        part=item.get("part"),
                        parts=tuple(item["parts"]),
                        due_day=date.fromisoformat(item["dueDay"]) if item.get("dueDay") else None,
                        overdue=bool(item.get("overdue", False)),
                    )
                    for item in lst["items"]
                ),
            )
            for lst in data["lists"]
        )
        return HubState(
            household_id=str(data["householdId"]),
            household=str(data["household"]),
            revision=int(data.get("revision", 0)),
            day=str(data.get("day", "")),
            part=str(data["part"]),
            lists=lists,
        )
    except (KeyError, TypeError, ValueError) as err:
        raise FamilyHubConnectionError("The hub's answer was not what was expected.") from err


class FamilyHubClient:
    """Talks to one hub with one key."""

    def __init__(self, session: aiohttp.ClientSession, url: str, key: str) -> None:
        self._session = session
        self._url = normalize_url(url)
        self._key = key

    async def state(self) -> HubState:
        return await self._request("GET", "/api/integration")

    async def set_done(self, person_id: str, chore_id: str, done: bool) -> HubState:
        return await self._request(
            "PUT",
            f"/api/integration/items/{chore_id}",
            {"personId": person_id, "done": done},
        )

    async def _request(self, method: str, path: str, body: dict | None = None) -> HubState:
        try:
            async with asyncio.timeout(TIMEOUT_SECONDS):
                async with self._session.request(
                    method,
                    f"{self._url}{path}",
                    json=body,
                    headers={"Authorization": f"Bearer {self._key}"},
                ) as response:
                    status = response.status
                    payload: Any = None
                    if status in (200, 400, 404, 409, 429):
                        try:
                            payload = await response.json(content_type=None)
                        except ValueError:
                            if status == 200:
                                raise
        except aiohttp.ClientError, TimeoutError, ValueError:
            raise FamilyHubConnectionError("The hub could not be reached.") from None

        if status in (401, 403):
            raise FamilyHubAuthError("The hub did not accept the key.")
        if status in (400, 404, 409):
            raise FamilyHubRefusedError(_message(payload))
        if status == 429:
            busy = "The hub is busy. Try again in a moment."
            raise FamilyHubRefusedError(_message(payload, busy))
        if status != 200:
            raise FamilyHubConnectionError(f"The hub answered with an error ({status}).")
        return _parse_state(payload)


def _message(payload: Any, fallback: str = "The hub refused that.") -> str:
    try:
        message = payload["error"]["message"]
        if isinstance(message, str) and message:
            return message
    except KeyError, TypeError:
        pass
    return fallback
