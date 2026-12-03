#!/bin/bash
cd "$(dirname "$0")"
P='{"tmin":0.65,"alpha":0.7,"gamma":5.0,"fh_greedy":true,"fh_admit":true,"seeded":false}'
while ! grep -q ALLDONE ../results/run_v3.log; do sleep 20; done
python3 runner.py v3wnopen ../results/v3wnopen.csv "$P" >> ../results/run_v3.log 2>&1
echo "v3wnopen done $(date +%T)" >> ../results/run_v3.log
echo ALLDONE2 >> ../results/run_v3.log
