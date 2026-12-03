# Stage 5 — TLS 1.3, Mutual Authentication and Attack Testing

## Alignment with manuscript
The manuscript's revised security design specifies certificate-authenticated TLS 1.3 between IoT devices and fog nodes, packet identity and authorisation checks, timestamp freshness, duplicate packet identifier rejection, and SHA-512 digests for off-chain record verification. It explicitly distinguishes TLS security from blockchain MSP identity and transaction validation. This implementation follows that separation.

## Implementation
- TLS server and client restrict protocol negotiation to TLS 1.3.
- Server requires a client certificate (`CERT_REQUIRED`) and verifies it against a configured CA.
- Client verifies server certificate and hostname.
- Application packet includes a unique packet ID, node ID, event type, outcome, evidence reference, timestamp and SHA-512 digest.
- Digest is recomputed over canonical JSON excluding the digest field.
- Replay guard rejects repeated packet IDs and packets outside a 30-second freshness window.
- Accepted events are written to a JSONL audit file.

SHA-512 is used as an integrity digest only. It is not a message authentication code and is not used as a substitute for TLS authentication or digital signatures.

## Attack/test cases
1. Valid mutual TLS client and valid event packet.
2. Client certificate signed by an untrusted CA.
3. Payload tampering after digest creation.
4. Replayed packet identifier.
5. Stale timestamp.
6. Unexpected packet fields / malformed schema.

## Test environment
The integration test creates a disposable local test CA, server certificate and two client certificates (trusted and rogue). It starts a local Python TLS server and attempts TLS 1.3 client connections. Generated private keys are test-only and must never be submitted as operational credentials.

## Scope and limitations
- This is a local software integration test, not a production network penetration test.
- It does not test TLS downgrade against a real proxy, certificate revocation, CA compromise, side channels, DoS resistance, or real IoT devices.
- Replay state is in-memory; a production multi-process deployment requires shared durable replay storage with atomic uniqueness.
- The JSONL audit log is local and not automatically committed to Fabric.
- Certificate lifecycle, rotation, revocation and hardware key protection remain deployment tasks.
- The TLS listener is a minimal newline-delimited JSON demonstration service, not a production API server.
- Results must be labelled as local integration/security tests, not physical testbed evidence.

## Extension of 3 December 2026
- Test certificates are ECDSA P-256. The signed-TLS test asserts TLS 1.3 and the cipher suite TLS_AES_128_GCM_SHA256.
- Device signature: the sender signs the SHA-512 digest with the private key of its certificate (ECDSA P-256 with SHA-256). With `--require-signature` the server verifies the signature against the certificate presented in the TLS handshake and keeps digest and signature in the audit record. This gives non-repudiation for accepted events; TLS alone does not, because both endpoints hold the session keys.
- Additional attack cases: a packet whose payload was changed and whose digest was recomputed, a packet signed with another key, and a packet without a signature.
- Checks run in this order: schema, digest, signature, freshness and replay. A rejected packet never enters the replay cache.
- Still not covered: denial of service, traffic analysis, certificate revocation, real IoT hardware, and integration with the Fabric ledger.
