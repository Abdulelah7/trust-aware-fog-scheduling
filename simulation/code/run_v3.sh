#!/bin/bash
# Final evaluation (v3): corrected failure model, design frozen on calibration seeds (calib3), fresh seeds 61-90.
cd "$(dirname "$0")"
P='{"tmin":0.65,"alpha":0.7,"gamma":5.0,"fh_greedy":true,"fh_admit":true,"seeded":false}'
for e in v3main v3fail v3trust v3homog v3delay v3weights v3scale_dev v3scale_sys; do
  python3 runner.py $e ../results/$e.csv "$P" >> ../results/run_v3.log 2>&1
  echo "$e done $(date +%T)" >> ../results/run_v3.log
done
echo ALLDONE >> ../results/run_v3.log
