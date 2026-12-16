"""Abfrage einer Oxygen.queue-Wartenummer per Meteor-DDP (Websocket)."""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any

import aiohttp

from .const import RE_TICKET_ID, WS_URL


class OxygenFehler(Exception):
    """Allgemeiner Fehler bei der Abfrage."""


class TicketNichtGefunden(OxygenFehler):
    """Die Wartenummer existiert nicht (mehr)."""


def ticket_id_aus(text: str | None) -> str | None:
    """Ticket-ID aus Link oder reiner ID."""
    if not text:
        return None
    text = text.strip()
    m = RE_TICKET_ID.search(text)
    return m.group(1) if m else None


def _ts(v: Any) -> float | None:
    if isinstance(v, dict) and "$date" in v:
        return v["$date"] / 1000.0
    return None


async def _dokumente(session: aiohttp.ClientSession, ticket_id: str) -> dict[str, dict]:
    docs: dict[str, dict] = {"tickets": {}, "calls": {}}
    async with asyncio.timeout(25):
        async with session.ws_connect(WS_URL, heartbeat=None) as ws:

            async def send(m: dict) -> None:
                await ws.send_str(json.dumps(m))

            await send({"msg": "connect", "version": "1", "support": ["1"]})
            await send({"msg": "sub", "id": "t", "name": "ticket", "params": [ticket_id]})
            pending = {"t"}
            async for raw in ws:
                if raw.type != aiohttp.WSMsgType.TEXT:
                    if raw.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                        raise OxygenFehler("Verbindung geschlossen")
                    continue
                m = json.loads(raw.data)
                msg = m.get("msg")
                if msg == "ping":
                    await send({"msg": "pong"})
                elif msg in ("added", "changed") and m.get("collection") in docs:
                    d = docs[m["collection"]].setdefault(m["id"], {})
                    d.update(m.get("fields", {}))
                elif msg == "ready":
                    subs = m.get("subs", [])
                    pending -= set(subs)
                    if "t" in subs:
                        me = docs["tickets"].get(ticket_id)
                        if not me:
                            raise TicketNichtGefunden(ticket_id)
                        system_id = me["system_id"]
                        await send({"msg": "sub", "id": "o", "name": "open_tickets", "params": [system_id]})
                        await send({"msg": "sub", "id": "c", "name": "calls", "params": [system_id]})
                        pending |= {"o", "c"}
                    if not pending:
                        break
                elif msg == "nosub":
                    raise TicketNichtGefunden(ticket_id)
    return docs


def auswerten(docs: dict[str, dict], ticket_id: str) -> dict[str, Any]:
    """Rohdaten in Kennzahlen umrechnen."""
    me = docs["tickets"][ticket_id]
    my_q = _ts(me.get("in_queue_date")) or 0
    state = me.get("state")
    if state == "open":
        ahead = sum(
            1
            for i, t in docs["tickets"].items()
            if i != ticket_id
            and t.get("state") == "open"
            and t.get("zone") == me.get("zone")
            and (_ts(t.get("in_queue_date")) or 0) < my_q
        )
    else:
        ahead = 0

    today = datetime.now(timezone.utc).date()
    calls = sorted(
        (
            c
            for c in docs["calls"].values()
            if _ts(c.get("call_date"))
            and datetime.fromtimestamp(_ts(c["call_date"]), timezone.utc).date() == today
        ),
        key=lambda c: _ts(c["call_date"]),
    )
    mpp = None
    if len(calls) >= 2:
        span = _ts(calls[-1]["call_date"]) - _ts(calls[0]["call_date"])
        mpp = round(span / 60 / (len(calls) - 1), 1)
    last = calls[-1] if calls else {}
    mein_aufruf = next(
        (
            c
            for c in reversed(calls)
            if c.get("ticket_id") == ticket_id or c.get("ticket_text") == me.get("ticket_text")
        ),
        None,
    )
    if mein_aufruf:
        state = "called"
        ahead = 0
    return {
        "ahead": ahead,
        "ticket": me.get("ticket_text"),
        "system_id": me.get("system_id"),
        "state": state,
        "zone": me.get("zone"),
        "last_call": last.get("ticket_text"),
        "last_call_time": datetime.fromtimestamp(_ts(last["call_date"]), timezone.utc).isoformat()
        if last
        else None,
        "last_call_room": last.get("terminal_text"),
        "room": mein_aufruf.get("terminal_text") if mein_aufruf else None,
        "minutes_per_patient": mpp,
        "eta_minutes": round(ahead * mpp) if mpp is not None else None,
    }


async def abfragen(session: aiohttp.ClientSession, ticket_id: str) -> dict[str, Any]:
    """Wartenummer abfragen."""
    try:
        docs = await _dokumente(session, ticket_id)
    except (aiohttp.ClientError, TimeoutError, json.JSONDecodeError) as err:
        raise OxygenFehler(str(err)) from err
    return auswerten(docs, ticket_id)
