# Blockchain-Integrated Trust-Aware Fog Computing — code and data

Code, configuration, and run-level results for the paper

> A. Alwabel and M. Numair, "Blockchain-Integrated Trust-Aware Fog Computing: A Multi-Objective Scheduling Framework for IoT Environments," submitted to *IEEE Access*.

Every number, table, and result figure in the paper can be recomputed from the files in this repository.

## Contents

| Folder | What it holds |
|---|---|
| `simulation/code/` | Scheduling simulator, schedulers, experiment definitions, statistics, and result figures |
| `simulation/results/` | One CSV row per run for every experiment (seeds included) |
| `fabric/` | Hyperledger Fabric network configuration, trust chaincode, load generator, and benchmark records |
| `security_tls/` | Mutual TLS 1.3 client and server with device signatures, and the 13 security tests |
| `crypto/` | Benchmark of the cryptographic operations |
| `figures/` | Figures of the paper and the scripts that draw the diagrams |

## Requirements

Python 3.13 with the packages in `requirements.txt` (`pip install -r requirements.txt`). The Fabric part needs Hyperledger Fabric v2.5.12 binaries and Go 1.24. The security tests need OpenSSL 3.

## Scheduling simulation

`sched.py` holds the Numba kernels: the feasibility-aware decoder, the objective with the deadline-miss penalty, the hybrid ITDO–POA operators, and the TDO-only, POA-only, PSO, and GA schedulers. Every metaheuristic gets the same budget of 4·N·K fitness evaluations. `sim.py` is the batch-stepped simulator. It models heterogeneous and malicious nodes, crashes, outages, heartbeat detection, requeueing and reassignment, the trust update with the measured Fabric commit delay, and the estimated energy model. `runner.py` defines every experiment.

```bash
cd simulation/code
./run_v3.sh && ./run_v3b.sh      # full evaluation (about 90 minutes on 2 cores)
python3 make_nums.py             # every quoted number -> nums.json
python3 report_v3.py             # tables of means, confidence intervals, and tests
python3 make_figs_v3.py          # result figures -> figures/
```

A single experiment is run with `python3 runner.py <experiment> <out.csv> '<json parameters>'`; the parameters of the final design are in `run_v3.sh`. A run depends only on its seed, so re-running reproduces the stored rows exactly, except for the measured decision time.

**Seeds.** Design options were chosen on calibration seeds 1001–1010 (`calib3.csv`) by a rule fixed in advance (highest mean success rate over two failure rates, lower energy breaks ties). All reported results use evaluation seeds 61–90.

| File in `simulation/results/` | Experiment |
|---|---|
| `calib3.csv` | design options on the calibration seeds |
| `v3main.csv` | main comparison, ablations, single-operator variants, PSO, baselines |
| `v3fail.csv` | failure injection (MTBF 3,600 / 900 / 300 / 120 s) |
| `v3trust.csv` | 10 / 20 / 30% malicious nodes and the trust-threshold sweep |
| `v3homog.csv` | identical fog nodes |
| `v3fallback_usage.csv` | use of the trust fallback in the main, failure-injection, and 10 / 30% malicious-node runs (`cd simulation/code/fallback && python3 fallback_usage.py`) |
| `v3delay.csv` | trust commit delay (measured Fabric delays, 30 s and 60 s, instant) |
| `v3weights.csv`, `v3wnopen.csv` | objective-weight sensitivity, with and without the deadline penalty |
| `v3scale_dev.csv` | 50–300 devices with 10 fog nodes |
| `v3scale_sys.csv` | 100–1,000 devices with 10–100 fog nodes (10 runs for 500 and 1,000 devices) |
| `v3scale_dev_capacity_dev150.csv` | per-seed node capacity and success rate at 150 devices |

### Baselines

The baselines are our re-implementations of the published decision rules, not the original authors' code.

- **PreLoFT-style** assigns each task to the node with the earliest estimated completion and requeues unfinished tasks.
- **HETS-style** is a genetic algorithm that minimizes energy and makespan with equal weights.
- **TrustFog-style** assigns each task to the earliest-completion node among those whose Bayesian (Beta) trust is at least 0.5. It does not reassign tasks.
- **PSO**, **TDO-only**, and **POA-only** use the same objective, constraints, decoder, and evaluation budget as the proposed scheduler.

## Hyperledger Fabric

Fabric v2.5.12 binaries ran natively on one host (2 vCPU, 7 GB RAM, Linux x86_64) with two peer organizations, one peer each, three Raft orderers, the channel `fogchannel`, and the endorsement policy `MAJORITY Endorsement`. The chaincode (`fabric/chaincode/main.go`) runs as a service.

Set `FABRIC_HOME` to a folder that contains the Fabric binaries in `bin/`, the Fabric `config/` folder, the files of `fabric/config/` in `net/`, the builder scripts in `ccaas/`, and the compiled chaincode and load generator in `cc/trustcc` and `load/loadgen`. Generate the certificates with `cryptogen generate --config=crypto-config.yaml --output=$FABRIC_HOME/net/organizations`, then run `up.sh`, `deploy.sh`, and `fabric/results/run_fabric.sh`. Run `go mod tidy` once in `chaincode/` and `loadgen/` to fetch the Go dependencies. No certificate or key is stored in this repository.

`fabric/results/` holds the functional test of the trust update, per-transaction latency at 10–300 tx/s for three batch timeouts, the closed-loop trust updates, ledger size, resource use, and peer metrics. `fabric/chaincode_coauthor_fixed/` is an alternative contract-API chaincode that was not used for the reported results (see its `CHANGES.md`).

## Security tests and cryptographic overhead

`security_tls/` contains the mutual TLS 1.3 server and client and its tests (see the README there). Test certificates are generated at run time by `scripts/generate_test_certs.sh`. `crypto/crypto_bench.py` measures the handshake, AES-128-GCM, SHA-512, and ECDSA P-256 operations; `crypto_results.json` holds the medians. These timings come from an x86-64 host, not from IoT hardware.

## Limitations

The scheduling results come from a simulation, energy is estimated from a power model, and the Fabric network ran on a single host. The paper discusses these limits.

## License

Code is released under the MIT License (`LICENSE`). Result files and figures are released under CC BY 4.0.

## Contact

Abdulelah Alwabel, a.alwabel@psau.edu.sa
