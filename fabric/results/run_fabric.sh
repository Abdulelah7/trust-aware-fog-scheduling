#!/bin/bash
# Fabric benchmark: batch timeouts x offered loads; functional test at default timeout
F=${FABRIC_HOME:-$HOME/fabric}; OUT="$(cd "$(dirname "$0")" && pwd)"; NET=$F/net; LG=$F/load/loadgen
echo "bt,phase,ledger_bytes_peer1" > $OUT/ledger.csv
echo "ts,bt,phase,rss_mb_total,cpu_pct_total" > $OUT/resources.csv
sample(){ while true; do r=$(ps -C orderer,peer,trustcc -o rss=,pcpu= | awk '{m+=$1;c+=$2} END{printf "%.1f,%.1f",m/1024,c}'); echo "$(date +%s),$1,$2,$r" >> $OUT/resources.csv; sleep 2; done; }
for BT in 2s 0.5s 0.2s; do
  $NET/up.sh $BT 500 > $OUT/up_$BT.log 2>&1; $NET/deploy.sh >> $OUT/up_$BT.log 2>&1; sleep 5
  [ "$BT" = "2s" ] && $LG -mode func > $OUT/functional_test_rerun.csv 2>$OUT/functional_test.err
  echo "$BT,start,$(du -sb $NET/data/peer1/ledgersData | cut -f1)" >> $OUT/ledger.csv
  for R in 10 25 50 100 200 300; do
    sample $BT rec$R & SP=$!
    $LG -mode bench -fn RecordTask -rate $R -dur 30 -tag "bt${BT}_r$R" -out $OUT/rec_bt${BT}_r$R.csv > /dev/null 2>&1
    kill $SP; sleep 3
  done
  echo "$BT,after_record,$(du -sb $NET/data/peer1/ledgersData | cut -f1)" >> $OUT/ledger.csv
  sample $BT trust & SP=$!
  CLOSED=1 $LG -mode bench -fn UpdateTrust -nodes 10 -dur 30 -tag "bt${BT}_trust" -out $OUT/trust_bt${BT}.csv > /dev/null 2>&1
  kill $SP
  echo "$BT,after_trust,$(du -sb $NET/data/peer1/ledgersData | cut -f1)" >> $OUT/ledger.csv
  curl -s http://127.0.0.1:9441/metrics > $OUT/peer1_metrics_bt$BT.txt
done
echo FINISHED > $OUT/DONE
