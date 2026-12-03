import hashlib, hmac, json, re, time
from dataclasses import dataclass
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

HEX512 = re.compile(r"^[0-9a-fA-F]{128}$")
HEXSIG = re.compile(r"^[0-9a-fA-F]{16,288}$")  # DER-encoded ECDSA signature, hex
BASE_FIELDS = {"packet_id","node_id","event_type","outcome","evidence_ref","timestamp","digest_sha512"}

class SecurityError(Exception):
    pass

@dataclass
class ReplayGuard:
    freshness_window_seconds: int = 30
    max_entries: int = 10000

    def __post_init__(self):
        self._seen = {}

    def accept(self, packet: dict, now: int | None = None) -> None:
        now = int(time.time()) if now is None else int(now)
        packet_id = packet.get("packet_id")
        ts = packet.get("timestamp")
        if not isinstance(packet_id, str) or not packet_id or len(packet_id) > 128:
            raise SecurityError("invalid packet identifier")
        if not isinstance(ts, int):
            raise SecurityError("timestamp must be an integer Unix timestamp")
        if abs(now - ts) > self.freshness_window_seconds:
            raise SecurityError("stale or future-dated packet")
        # Expire old identifiers before checking the incoming packet.
        expiry = now - self.freshness_window_seconds
        self._seen = {k:v for k,v in self._seen.items() if v >= expiry}
        if packet_id in self._seen:
            raise SecurityError("replayed packet identifier")
        if len(self._seen) >= self.max_entries:
            raise SecurityError("replay cache capacity reached; fail closed")
        self._seen[packet_id] = ts

def canonical_payload(packet: dict) -> bytes:
    payload = {k:v for k,v in packet.items() if k not in {"digest_sha512","signature"}}
    return json.dumps(payload, sort_keys=True, separators=(",",":"), ensure_ascii=False).encode("utf-8")

def verify_digest(packet: dict) -> None:
    supplied = packet.get("digest_sha512")
    if not isinstance(supplied,str) or not HEX512.fullmatch(supplied):
        raise SecurityError("invalid SHA-512 digest format")
    expected = hashlib.sha512(canonical_payload(packet)).hexdigest()
    if not hmac.compare_digest(expected, supplied):
        raise SecurityError("payload digest mismatch")

def sign_packet(packet: dict, private_key) -> dict:
    """Device signature for non-repudiation: ECDSA (SHA-256) over the packet's
    SHA-512 digest, made with the private key of the device certificate."""
    signature = private_key.sign(bytes.fromhex(packet["digest_sha512"]), ec.ECDSA(hashes.SHA256()))
    signed = dict(packet)
    signed["signature"] = signature.hex()
    return signed

def verify_signature(packet: dict, public_key) -> None:
    """Check the device signature against the public key of the certificate
    that the sender presented in the TLS handshake."""
    supplied = packet.get("signature")
    if public_key is None:
        raise SecurityError("no public key available to verify the device signature")
    if not isinstance(supplied, str) or not HEXSIG.fullmatch(supplied) or len(supplied) % 2:
        raise SecurityError("missing or malformed device signature")
    try:
        public_key.verify(bytes.fromhex(supplied), bytes.fromhex(packet["digest_sha512"]), ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        raise SecurityError("device signature does not verify")

def make_packet(packet_id: str, node_id: str, event_type: str, outcome: str,
                evidence_ref: str, timestamp: int | None = None) -> dict:
    timestamp = int(time.time()) if timestamp is None else int(timestamp)
    packet = {
        "packet_id": packet_id,
        "node_id": node_id,
        "event_type": event_type,
        "outcome": outcome,
        "evidence_ref": evidence_ref,
        "timestamp": timestamp
    }
    packet["digest_sha512"] = hashlib.sha512(canonical_payload(packet)).hexdigest()
    return packet

def validate_packet(packet: Any, replay_guard: ReplayGuard, now: int | None = None,
                    public_key=None, require_signature: bool = False) -> None:
    """Application-level checks, in this order: schema, digest, device signature
    (when a public key is given or a signature is required), freshness and replay.
    The replay cache is updated last, so a rejected packet never enters it."""
    if not isinstance(packet, dict):
        raise SecurityError("packet must be a JSON object")
    if set(packet.keys()) - {"signature"} != BASE_FIELDS:
        raise SecurityError("packet schema mismatch")
    for key in ("node_id","event_type","outcome","evidence_ref"):
        if not isinstance(packet[key],str) or not packet[key]:
            raise SecurityError(f"invalid {key}")
    if packet["event_type"] not in {"TASK_RESULT","FAULT","SCHEDULING"}:
        raise SecurityError("unsupported event type")
    if packet["outcome"] not in {"SUCCESS","FAILURE","OBSERVED"}:
        raise SecurityError("unsupported outcome")
    verify_digest(packet)
    if require_signature or public_key is not None:
        verify_signature(packet, public_key)
    replay_guard.accept(packet, now=now)
