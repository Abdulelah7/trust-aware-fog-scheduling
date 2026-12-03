#!/bin/bash
set -e
source "${FABRIC_HOME:-$HOME/fabric}/net/env.sh"
W=$N/data/pkg; mkdir -p $W && cd $W
cat > connection.json <<J
{"address":"127.0.0.1:9999","dial_timeout":"10s","tls_required":false}
J
echo '{"type":"ccaas","label":"trust_1.0"}' > metadata.json
tar czf code.tar.gz connection.json; tar czf trust.tgz metadata.json code.tar.gz
for o in 1 2; do setorg $o; peer lifecycle chaincode install trust.tgz >/dev/null 2>&1; done
PKG=$(peer lifecycle chaincode calculatepackageid trust.tgz)
pkill -f trustcc 2>/dev/null || true
CHAINCODE_ID=$PKG CHAINCODE_SERVER_ADDRESS=127.0.0.1:9999 nohup $F/cc/trustcc > $N/logs/cc.log 2>&1 &
sleep 1
OC="-o 127.0.0.1:7050 --ordererTLSHostnameOverride orderer1.example.com --tls --cafile $ORDERER_CA"
for o in 1 2; do setorg $o; peer lifecycle chaincode approveformyorg $OC -C fogchannel -n trust -v 1.0 --package-id $PKG --sequence 1 >/dev/null 2>&1; done
P1="--peerAddresses 127.0.0.1:7051 --tlsRootCertFiles $O/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt"
P2="--peerAddresses 127.0.0.1:9051 --tlsRootCertFiles $O/peerOrganizations/org2.example.com/peers/peer0.org2.example.com/tls/ca.crt"
setorg 1
peer lifecycle chaincode commit $OC -C fogchannel -n trust -v 1.0 --sequence 1 $P1 $P2 2>&1 | tail -1
sleep 3
peer chaincode invoke $OC -C fogchannel -n trust $P1 $P2 --waitForEvent -c '{"Args":["SetParams","{\"alpha\":0.7,\"b1\":0.4,\"b2\":0.3,\"b3\":0.3,\"tmin\":0.45,\"init\":0.6,\"monitor_msp\":\"Org1MSP\"}"]}' 2>&1 | tail -1
for n in 1 2 3 4 5 6 7 8 9 10; do peer chaincode invoke $OC -C fogchannel -n trust $P1 $P2 -c "{\"Args\":[\"RegisterNode\",\"fog$n\"]}" >/dev/null 2>&1; done
sleep 3
peer chaincode query -C fogchannel -n trust -c '{"Args":["GetTrust","fog3"]}'
