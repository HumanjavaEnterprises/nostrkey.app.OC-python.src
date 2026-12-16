"""Tests for RelayClient: verified subscribe and OK matching on publish."""

import asyncio
import json
import socket

import pytest

import nostrkey.relay as relay_module
from nostrkey.events import UnsignedEvent, sign_event
from nostrkey.keys import generate_keypair
from nostrkey.relay import RelayClient

RELAY = "wss://relay.example.com"


@pytest.fixture(autouse=True)
def _public_dns(monkeypatch):
    """Resolve the fake test relay hostname to a public IP (no real DNS)."""
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, *a, **k: [
            (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("8.8.8.8", port))
        ],
    )


class FakeRelaySocket:
    """Fake relay websocket: replies to each sent message via a responder."""

    def __init__(self, responder):
        self.responder = responder
        self._queue = asyncio.Queue()

    async def send(self, msg):
        for raw in self.responder(json.loads(msg)):
            self._queue.put_nowait(raw)

    async def recv(self):
        return await self._queue.get()

    def __aiter__(self):
        return self

    async def __anext__(self):
        return await self._queue.get()

    async def close(self):
        pass


def _client(responder) -> RelayClient:
    client = RelayClient(RELAY)
    client._ws = FakeRelaySocket(responder)
    return client


def _signed(content="hello"):
    priv, _ = generate_keypair()
    return sign_event(priv, UnsignedEvent(kind=1, content=content))


def _subscription(*payloads):
    """Responder that answers a REQ with the given payloads, then EOSE.

    A dict payload is wrapped as an EVENT for the subscription; a str
    payload is sent as a raw relay message.
    """

    def responder(msg):
        sub_id = msg[1]
        out = [p if isinstance(p, str) else json.dumps(["EVENT", sub_id, p]) for p in payloads]
        return out + [json.dumps(["EOSE", sub_id])]

    return responder


async def _collect(client, **kwargs):
    return [e async for e in client.subscribe([{"kinds": [1]}], **kwargs)]


async def test_subscribe_yields_valid_event():
    event = _signed()
    got = await _collect(_client(_subscription(event.to_dict())))
    assert [e.id for e in got] == [event.id]


async def test_subscribe_drops_forged_signature():
    good = _signed("good")
    forged = _signed("forged").to_dict()
    forged["sig"] = "00" * 64
    got = await _collect(_client(_subscription(forged, good.to_dict())))
    assert [e.id for e in got] == [good.id]


async def test_subscribe_drops_tampered_content():
    tampered = _signed().to_dict()
    tampered["content"] = "something else"
    assert await _collect(_client(_subscription(tampered))) == []


async def test_subscribe_skips_malformed_messages():
    good = _signed()
    missing = good.to_dict()
    del missing["sig"]
    wrong_type = dict(good.to_dict(), kind="1")
    bad_tags = dict(good.to_dict(), tags=[["p", 5]])
    non_hex = dict(good.to_dict(), id="é" * 64)
    payloads = [
        "not json",
        json.dumps({"not": "a list"}),
        json.dumps([]),
        json.dumps(["EVENT"]),
        missing,
        wrong_type,
        bad_tags,
        non_hex,
        json.dumps(["EVENT", "other-sub", "a string event"]),
        good.to_dict(),
    ]
    got = await _collect(_client(_subscription(*payloads)))
    assert [e.id for e in got] == [good.id]


async def test_subscribe_verify_false_yields_unverified_but_skips_malformed():
    forged = _signed().to_dict()
    forged["sig"] = "00" * 64
    missing = dict(forged)
    del missing["pubkey"]
    got = await _collect(_client(_subscription(missing, forged)), verify=False)
    assert [e.id for e in got] == [forged["id"]]


async def test_publish_waits_for_matching_ok():
    event = _signed()

    def responder(msg):
        return [
            json.dumps(["NOTICE", "hello"]),
            "not json",
            json.dumps(["OK", "ab" * 32, False, "someone else"]),
            json.dumps(["OK", event.id, True, ""]),
        ]

    assert await _client(responder).publish(event) is True


async def test_publish_rejected_by_matching_ok():
    event = _signed()

    def responder(msg):
        return [
            json.dumps(["OK", "ab" * 32, True, ""]),
            json.dumps(["OK", event.id, False, "blocked"]),
        ]

    assert await _client(responder).publish(event) is False


async def test_publish_times_out_without_matching_ok(monkeypatch):
    monkeypatch.setattr(relay_module, "PUBLISH_TIMEOUT", 0.2)
    event = _signed()

    def responder(msg):
        return [json.dumps(["OK", "ab" * 32, True, ""])]

    with pytest.raises(asyncio.TimeoutError):
        await _client(responder).publish(event)


def test_client_rejects_ws_by_default():
    with pytest.raises(ValueError, match="allow_insecure"):
        RelayClient("ws://relay.example.com")


def test_client_allows_ws_when_opted_in():
    assert RelayClient("ws://relay.example.com", allow_insecure=True).url.startswith("ws://")
