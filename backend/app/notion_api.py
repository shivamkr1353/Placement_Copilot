"""Notion transport. Mutations are never automatically replayed."""

import asyncio
from time import monotonic
from uuid import UUID

import httpx2 as http

from .observability import log_event

VERSION = "2025-09-03"


class Stop(Exception):
    def __init__(self, code="review_required", status=409):
        self.code, self.status = code, status


def require(ok, code="review_required", status=409):
    if not ok:
        raise Stop(code, status)


def plain(parts):
    return "".join(part["plain_text"] for part in parts)


def rich(text):
    require(0 < len(text.encode("utf-16-le")) <= 4000, "too_long", 422)
    return [{"type": "text", "text": {"content": text}}]


class Notion:
    def __init__(self, client, operation, token=""):
        self.client = client
        self.operation = operation
        self.token = token
        self.calls = 0

    async def call(self, path, body=None, *, write=False, auth=None, method=None):
        stage = path.split("/")[0]
        for attempt in range(3):
            self.calls += 1
            require(self.calls <= 50, "limit", 503)
            start = monotonic()
            headers = {"Notion-Version": VERSION}
            if auth is None:
                headers["Authorization"] = "Bearer " + self.token
            outcome = "interrupted"
            delay = 0.25 * 2**attempt
            try:
                response = await self.client.request(
                    method or ("GET" if body is None else "POST"),
                    "https://api.notion.com/v1/" + path,
                    headers=headers,
                    json=body,
                    auth=auth,
                )
                status = response.status_code
                outcome = str(status)
                if status in (401, 403, 404):
                    raise Stop("reconnect", 403)
                if status == 429:
                    delay = max(delay, float(response.headers.get("Retry-After", "1")))
                elif 200 <= status < 300:
                    return response.json()
                elif status < 500:
                    raise Stop("provider_rejected", 422)
            except http.TransportError:
                outcome = "transport"
            finally:
                log_event(
                    "notion_call",
                    operation=self.operation,
                    stage=stage,
                    latency_ms=round((monotonic() - start) * 1000),
                    retry=attempt,
                    pricing="unpriced",
                    cost_usd=None,
                    outcome=outcome,
                )
            # A 429 explicitly rejects this request. Observe the full cooldown
            # before returning control. Do not replay a mutation or exchange.
            if outcome == "429" and (write or auth or attempt == 2):
                await asyncio.sleep(delay)
                raise Stop("throttled", 429)
            if write or auth or attempt == 2:
                raise Stop("uncertain" if write else "unavailable", 503)
            await asyncio.sleep(delay)
        raise Stop("unavailable", 503)

    async def list_all(self, path, body=None):
        rows = []
        cursor = None
        for _ in range(3):
            if body is None:
                from urllib.parse import urlencode

                query = "?" + urlencode({"start_cursor": cursor}) if cursor else ""
                data = await self.call(path + query)
            else:
                data = await self.call(
                    path, {**body, **({"start_cursor": cursor} if cursor else {})}
                )
            rows.extend(data["results"])
            if data["has_more"] is False:
                return rows
            cursor = data["next_cursor"]
            require(cursor, "limit", 503)
        raise Stop("limit", 503)

    async def destinations(self):
        rows = await self.list_all(
            "search", {"filter": {"property": "object", "value": "data_source"}}
        )
        return [
            {
                "id": str(UUID(row["id"])),
                "name": plain(row["title"]),
                "database": row["parent"]["database_id"],
            }
            for row in rows
            if row["object"] == "data_source" and not row.get("in_trash")
        ]

    async def schema(self, source):
        data = await self.call(f"data_sources/{source}")
        require(not data.get("in_trash") and not data.get("archived"), "reconnect", 403)
        return {
            "name": plain(data["title"]),
            "database": data["parent"]["database_id"],
            "properties": [
                {"name": name, "id": p["id"], "type": p["type"]}
                for name, p in data["properties"].items()
            ],
        }

    async def find(self, source, key_id, key):
        data = await self.call(
            f"data_sources/{source}/query",
            {
                "filter": {"property": key_id, "rich_text": {"equals": key}},
                "page_size": 2,
            },
        )
        require(not data["has_more"] and len(data["results"]) <= 1, "ambiguous")
        if not data["results"]:
            return None
        row = data["results"][0]
        require(not row.get("in_trash") and not row.get("archived"))
        return row
