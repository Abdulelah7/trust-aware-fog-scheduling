# TLS 1.3 security tests

Mutual-TLS server and client, packet protocol, and attack tests. The package was
prepared by a co-author (Stage 5, seven tests) and extended on 3 December 2026:

- the disposable test certificates are now ECDSA P-256 (they were RSA), to match the manuscript;
- the server used in the signature tests is restricted to `TLS_AES_128_GCM_SHA256`
  through `config/openssl_tls13.cnf`, and the test asserts the negotiated suite;
- each packet can carry a device signature (ECDSA P-256 over the SHA-512 digest).
  With `--require-signature`, the server verifies it against the certificate the
  client presented in the TLS handshake and stores it in the audit record;
- an authenticated client now receives the rejection reason inside the TLS session;
- six tests were added in `tests/test_signature.py`.

Run from this folder: `python3 -m pytest -v tests` (needs the OpenSSL CLI and the
Python `cryptography` package). The tests create disposable certificates in
`certs/`; never publish those keys.

Results: `test_run_2026-12-03.txt` (13 tests, all passed). The earlier run of the
original seven tests is kept in `test_run_2026-12-02.txt`.

The TLS service is tested on its own. It is not connected to the Fabric network:
accepted events go to a local audit file, not to the ledger.
