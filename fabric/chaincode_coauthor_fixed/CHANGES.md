# Co-author chaincode (Stage 4) — fixes applied 2026-12-02

Source: co-author's package `stage4/chaincode/trustcc/contract.go`.

1. **Deterministic timestamps.** `time.Now()` was replaced with the transaction timestamp (`GetTxTimestamp`). With two endorsing organizations, `time.Now()` gives each peer a different write set, so every transaction would fail endorsement.
2. **Replay and stale-evidence protection.** `UpdateTrust` now rejects a reused `updateID`. It also requires the caller to state the node's current `TrustVersion`, so a replayed or out-of-date update is rejected.
3. **Fixed trust parameters.** α and β1–β3 are no longer passed with each update. An admin stores them once with `SetTrustParams`, and every update uses those stored values.
4. The import path was changed to `fabric-contract-api-go/v2` (v2.0.0). The fixed contract compiles and its unit tests pass (`go test`: ok).

It was not deployed live, because its role checks need the `app.role` certificate attribute, which requires Fabric CA enrollment. The chaincode used for all reported Fabric results is `../chaincode/main.go`, which implements the same protections and was tested live.
