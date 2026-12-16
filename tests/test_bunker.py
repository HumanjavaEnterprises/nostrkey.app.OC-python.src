"""Tests for the NIP-46 bunker client (connect flow, normalization, timeout)."""

import asyncio
import json
import socket

import pytest

import nostrkey.bunker as bunker_module
from nostrkey.bunker import BunkerClient
from nostrkey.crypto import decrypt, encrypt
from nostrkey.events import UnsignedEvent, sign_event
from nostrkey.keys import generate_keypair, hex_to_npub

RELAY = "wss://relay.example.com"


@pytest.fixture(autouse=True)
def _public_dns(monkeypatch):
    """Resolve the fake test relay hostname to a public IP (no real DNS).

    validate_relay_url now resolves DNS hostnames and fails closed, so the
    fake relay hostname must appear to resolve publicly for these tests.
    """
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, *a, **k: [
            (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("8.8.8.8", port))
        ],
    )


class FakeWebSocket:
    """Minimal fake relay websocket.

    Records everything the client sends and lets a responder callable queue
    raw relay messages back to the client. With no responder, the client
    never receives a response (used for the timeout test).
    """

    def __init__(self, responder=None):
        self.sent = []
        self.responder = responder
        self.closed = False
        self._queue = asyncio.Queue()

    async def send(self, msg):
        self.sent.append(msg)
        if self.responder:
            for raw in self.responder(self, msg):
                self._queue.put_nowait(raw)

    def __aiter__(self):
        return self

    async def __anext__(self):
        return await self._queue.get()

    async def close(self):
        self.closed = True


def make_signer_responder(remote_privkey, remote_pubkey, result=None, error=None):
    """Build a responder that decrypts NIP-46 requests and answers them."""
    state = {"sub_id": None, "requests": []}

    def responder(ws, msg):
        data = json.loads(msg)
        if data[0] == "REQ":
            state["sub_id"] = data[1]
            return []
        if data[0] == "EVENT":
            evt = data[1]
            request = json.loads(decrypt(remote_privkey, evt["pubkey"], evt["content"]))
            state["requests"].append(request)
            response = {"id": request["id"]}
            if error is not None:
                response["error"] = error
            else:
                response["result"] = "ack" if result is None else result
            ciphertext = encrypt(remote_privkey, evt["pubkey"], json.dumps(response))
            signed = sign_event(
                remote_privkey,
                UnsignedEvent(kind=24133, content=ciphertext, tags=[["p", evt["pubkey"]]]),
            )
            return [json.dumps(["EVENT", state["sub_id"], signed.to_dict()])]
        return []

    responder.state = state
    return responder


def patch_ws(monkeypatch, fake_ws):
    async def fake_connect(url, **kwargs):
        fake_ws.url = url
        return fake_ws

    monkeypatch.setattr(bunker_module.websockets, "connect", fake_connect)


async def test_connect_npub_url_normalized_to_hex(monkeypatch):
    """npub-form bunker URLs must be normalized to hex everywhere."""
    remote_priv, remote_pub = generate_keypair()
    client_priv, client_pub = generate_keypair()
    responder = make_signer_responder(remote_priv, remote_pub)
    ws = FakeWebSocket(responder)
    patch_ws(monkeypatch, ws)

    client = BunkerClient(client_priv)
    await client.connect(f"bunker://{hex_to_npub(remote_pub)}?relay={RELAY}")

    assert client._remote_pubkey == remote_pub

    # The REQ authors filter and the request p-tag must both use hex
    req = json.loads(ws.sent[0])
    assert req[0] == "REQ"
    assert req[2]["authors"] == [remote_pub]
    assert req[2]["#p"] == [client_pub]
    evt = json.loads(ws.sent[1])[1]
    assert ["p", remote_pub] in evt["tags"]


async def test_connect_hex_url_still_works(monkeypatch):
    remote_priv, remote_pub = generate_keypair()
    client_priv, _ = generate_keypair()
    ws = FakeWebSocket(make_signer_responder(remote_priv, remote_pub))
    patch_ws(monkeypatch, ws)

    client = BunkerClient(client_priv)
    await client.connect(f"bunker://{remote_pub}?relay={RELAY}")
    assert client._remote_pubkey == remote_pub


async def test_connect_params_are_remote_pubkey_and_secret(monkeypatch):
    """NIP-46: connect params = [remote-signer-pubkey, optional-secret]."""
    remote_priv, remote_pub = generate_keypair()
    client_priv, _ = generate_keypair()
    responder = make_signer_responder(remote_priv, remote_pub)
    ws = FakeWebSocket(responder)
    patch_ws(monkeypatch, ws)

    client = BunkerClient(client_priv)
    await client.connect(f"bunker://{remote_pub}?relay={RELAY}&secret=s3cret")

    request = responder.state["requests"][0]
    assert request["method"] == "connect"
    assert request["params"] == [remote_pub, "s3cret"]


async def test_connect_without_secret_sends_empty_string(monkeypatch):
    remote_priv, remote_pub = generate_keypair()
    client_priv, _ = generate_keypair()
    responder = make_signer_responder(remote_priv, remote_pub)
    ws = FakeWebSocket(responder)
    patch_ws(monkeypatch, ws)

    client = BunkerClient(client_priv)
    await client.connect(f"bunker://{remote_pub}?relay={RELAY}")

    request = responder.state["requests"][0]
    assert request["params"] == [remote_pub, ""]


async def test_connect_accepts_echoed_secret_result(monkeypatch):
    remote_priv, remote_pub = generate_keypair()
    client_priv, _ = generate_keypair()
    ws = FakeWebSocket(make_signer_responder(remote_priv, remote_pub, result="s3cret"))
    patch_ws(monkeypatch, ws)

    client = BunkerClient(client_priv)
    await client.connect(f"bunker://{remote_pub}?relay={RELAY}&secret=s3cret")
    assert client._remote_pubkey == remote_pub


async def test_connect_error_response_raises(monkeypatch):
    remote_priv, remote_pub = generate_keypair()
    client_priv, _ = generate_keypair()
    ws = FakeWebSocket(make_signer_responder(remote_priv, remote_pub, error="unauthorized"))
    patch_ws(monkeypatch, ws)

    client = BunkerClient(client_priv)
    with pytest.raises(RuntimeError, match="unauthorized"):
        await client.connect(f"bunker://{remote_pub}?relay={RELAY}")


async def test_connect_malformed_netloc_raises(monkeypatch):
    client_priv, _ = generate_keypair()
    patch_ws(monkeypatch, FakeWebSocket())
    client = BunkerClient(client_priv)

    with pytest.raises(ValueError):
        await client.connect(f"bunker://not-a-pubkey?relay={RELAY}")
    with pytest.raises(ValueError):
        await client.connect(f"bunker://npub1invalid?relay={RELAY}")


async def test_connect_timeout_raises(monkeypatch):
    """A non-responsive signer must raise TimeoutError, not hang forever."""
    _, remote_pub = generate_keypair()
    client_priv, _ = generate_keypair()
    ws = FakeWebSocket()  # no responder: never answers
    patch_ws(monkeypatch, ws)

    client = BunkerClient(client_priv)
    with pytest.raises(TimeoutError, match="connect"):
        await client.connect(f"bunker://{remote_pub}?relay={RELAY}", timeout=0.2)


async def _connected_client(monkeypatch, responder):
    client_priv, _ = generate_keypair()
    ws = FakeWebSocket(responder)
    patch_ws(monkeypatch, ws)
    client = BunkerClient(client_priv)
    await client.connect(f"bunker://{responder.remote_pub}?relay={RELAY}")
    return client


def make_signing_responder(mutate=None, user_privkey=None):
    """Signer that answers sign_event by signing the requested event.

    `mutate` edits the event template before signing (a dishonest signer);
    `user_privkey` signs with a user key distinct from the transport key.
    """
    remote_priv, remote_pub = generate_keypair()
    base = make_signer_responder(remote_priv, remote_pub)

    def responder(ws, msg):
        data = json.loads(msg)
        if data[0] != "EVENT":
            return base(ws, msg)
        evt = data[1]
        request = json.loads(decrypt(remote_priv, evt["pubkey"], evt["content"]))
        if request["method"] != "sign_event":
            return base(ws, msg)
        template = json.loads(request["params"][0])
        if mutate:
            mutate(template)
        signed = sign_event(user_privkey or remote_priv, UnsignedEvent(**template)).to_dict()
        if mutate:
            mutate(signed, signed=True)
        response = {"id": request["id"], "result": json.dumps(signed)}
        ciphertext = encrypt(remote_priv, evt["pubkey"], json.dumps(response))
        wrapper = sign_event(
            remote_priv,
            UnsignedEvent(kind=24133, content=ciphertext, tags=[["p", evt["pubkey"]]]),
        )
        return [json.dumps(["EVENT", base.state["sub_id"], wrapper.to_dict()])]

    responder.remote_pub = remote_pub
    return responder


async def test_sign_event_returns_verified_event(monkeypatch):
    client = await _connected_client(monkeypatch, make_signing_responder())
    signed = await client.sign_event(kind=1, content="hello", tags=[["t", "x"]])
    assert (signed.kind, signed.content, signed.tags) == (1, "hello", [["t", "x"]])


async def test_sign_event_accepts_user_key_distinct_from_transport_key(monkeypatch):
    user_priv, user_pub = generate_keypair()
    client = await _connected_client(monkeypatch, make_signing_responder(user_privkey=user_priv))
    signed = await client.sign_event(kind=1, content="hello")
    assert signed.pubkey == user_pub


@pytest.mark.parametrize(
    "field,value",
    [("content", "something else"), ("kind", 0), ("tags", [["p", "ab" * 32]]), ("created_at", 1)],
)
async def test_sign_event_rejects_validly_signed_but_different_event(monkeypatch, field, value):
    def mutate(evt, signed=False):
        if not signed:
            evt[field] = value

    client = await _connected_client(monkeypatch, make_signing_responder(mutate))
    with pytest.raises(ValueError, match="does not match"):
        await client.sign_event(kind=1, content="hello")


async def test_sign_event_rejects_bad_signature(monkeypatch):
    def mutate(evt, signed=False):
        if signed:
            evt["sig"] = "00" * 64

    client = await _connected_client(monkeypatch, make_signing_responder(mutate))
    with pytest.raises(ValueError, match="verification"):
        await client.sign_event(kind=1, content="hello")


async def test_sign_event_rejects_malformed_event(monkeypatch):
    def mutate(evt, signed=False):
        if signed:
            del evt["sig"]

    client = await _connected_client(monkeypatch, make_signing_responder(mutate))
    with pytest.raises(ValueError, match="malformed"):
        await client.sign_event(kind=1, content="hello")


async def test_malformed_relay_messages_are_skipped(monkeypatch):
    garbage = [
        "not json",
        json.dumps({"not": "a list"}),
        json.dumps([]),
        json.dumps(["NOTICE"]),
        json.dumps(["EVENT", "x"]),
    ]
    inner = make_signing_responder()

    def responder(ws, msg):
        out = inner(ws, msg)
        if json.loads(msg)[0] != "EVENT":
            return out
        sub_id = json.loads(ws.sent[0])[1]
        return garbage + [json.dumps(["EVENT", sub_id, "a string event"])] + out

    responder.remote_pub = inner.remote_pub
    client = await _connected_client(monkeypatch, responder)
    signed = await client.sign_event(kind=1, content="hello")
    assert signed.content == "hello"


async def test_response_wrapper_with_bad_signature_is_ignored(monkeypatch):
    inner = make_signing_responder()
    state = {"tamper": False}

    def responder(ws, msg):
        out = inner(ws, msg)
        if not state["tamper"]:
            return out
        tampered = []
        for raw in out:
            data = json.loads(raw)
            if data[0] == "EVENT":
                data[2]["sig"] = "00" * 64
            tampered.append(json.dumps(data))
        return tampered

    responder.remote_pub = inner.remote_pub
    client = await _connected_client(monkeypatch, responder)
    state["tamper"] = True
    with pytest.raises(TimeoutError):
        await client._send_request("get_public_key", [], timeout=0.2)


async def test_non_object_response_is_ignored(monkeypatch):
    """A signer reply that decrypts to a JSON list must not crash the client."""
    remote_priv, remote_pub = generate_keypair()
    base = make_signer_responder(remote_priv, remote_pub)
    state = {"connected": False}

    def responder(ws, msg):
        data = json.loads(msg)
        if data[0] != "EVENT" or not state["connected"]:
            return base(ws, msg)
        evt = data[1]
        ciphertext = encrypt(remote_priv, evt["pubkey"], json.dumps(["not", "an", "object"]))
        wrapper = sign_event(
            remote_priv,
            UnsignedEvent(kind=24133, content=ciphertext, tags=[["p", evt["pubkey"]]]),
        )
        return [json.dumps(["EVENT", base.state["sub_id"], wrapper.to_dict()])]

    responder.remote_pub = remote_pub
    client = await _connected_client(monkeypatch, responder)
    state["connected"] = True
    with pytest.raises(TimeoutError):
        await client._send_request("get_public_key", [], timeout=0.2)


async def test_sign_event_rejects_non_json_result(monkeypatch):
    remote_priv, remote_pub = generate_keypair()
    responder = make_signer_responder(remote_priv, remote_pub, result="not json")
    responder.remote_pub = remote_pub
    client = await _connected_client(monkeypatch, responder)
    with pytest.raises(ValueError, match="malformed"):
        await client.sign_event(kind=1, content="hello")
