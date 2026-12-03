#!/bin/bash
# usage: up.sh <BatchTimeout e.g. 2s> <MaxMessageCount e.g. 500>
set -e
BT=${1:-2s}; MMC=${2:-500}
F=${FABRIC_HOME:-$HOME/fabric}; N=$F/net; O=$N/organizations; export PATH=$F/bin:$PATH FABRIC_CFG_PATH=$F/config
pkill -x orderer 2>/dev/null || true; pkill -f 'peer node start' 2>/dev/null || true; pkill -f trustcc 2>/dev/null || true; sleep 1
rm -rf $N/data; mkdir -p $N/data $N/logs
sed -e "s|__FABRIC_HOME__|$F|g" -e "s/__BT__/$BT/" -e "s/__MMC__/$MMC/" $N/configtx.tmpl > $N/data/configtx.yaml
configtxgen -configPath $N/data -profile FogChannel -outputBlock $N/data/fog.block -channelID fogchannel >/dev/null 2>&1
OD=$O/ordererOrganizations/example.com
for i in 1 2 3; do
  P=$((7050+(i-1)*100)); A=$((P+3)); OPS=$((8440+i))
  D=$OD/orderers/orderer$i.example.com
  env ORDERER_GENERAL_LISTENADDRESS=127.0.0.1 ORDERER_GENERAL_LISTENPORT=$P ORDERER_GENERAL_LOCALMSPID=OrdererMSP \
   ORDERER_GENERAL_LOCALMSPDIR=$D/msp ORDERER_GENERAL_TLS_ENABLED=true ORDERER_GENERAL_TLS_PRIVATEKEY=$D/tls/server.key \
   ORDERER_GENERAL_TLS_CERTIFICATE=$D/tls/server.crt ORDERER_GENERAL_TLS_ROOTCAS=[$D/tls/ca.crt] \
   ORDERER_GENERAL_CLUSTER_CLIENTCERTIFICATE=$D/tls/server.crt ORDERER_GENERAL_CLUSTER_CLIENTPRIVATEKEY=$D/tls/server.key \
   ORDERER_GENERAL_CLUSTER_ROOTCAS=[$D/tls/ca.crt] ORDERER_GENERAL_BOOTSTRAPMETHOD=none ORDERER_CHANNELPARTICIPATION_ENABLED=true \
   ORDERER_ADMIN_TLS_ENABLED=true ORDERER_ADMIN_TLS_CERTIFICATE=$D/tls/server.crt ORDERER_ADMIN_TLS_PRIVATEKEY=$D/tls/server.key \
   ORDERER_ADMIN_TLS_ROOTCAS=[$D/tls/ca.crt] ORDERER_ADMIN_TLS_CLIENTROOTCAS=[$D/tls/ca.crt] ORDERER_ADMIN_LISTENADDRESS=127.0.0.1:$A \
   ORDERER_OPERATIONS_LISTENADDRESS=127.0.0.1:$OPS ORDERER_METRICS_PROVIDER=prometheus \
   ORDERER_FILELEDGER_LOCATION=$N/data/orderer$i ORDERER_CONSENSUS_WALDIR=$N/data/orderer$i/wal ORDERER_CONSENSUS_SNAPDIR=$N/data/orderer$i/snap \
   nohup orderer > $N/logs/orderer$i.log 2>&1 &
done
for o in 1 2; do
  P=$((7051+(o-1)*2000)); D=$O/peerOrganizations/org$o.example.com/peers/peer0.org$o.example.com
  env CORE_PEER_ID=peer0.org$o CORE_PEER_ADDRESS=127.0.0.1:$P CORE_PEER_LISTENADDRESS=127.0.0.1:$P \
   CORE_PEER_CHAINCODEADDRESS=127.0.0.1:$((P+1)) CORE_PEER_CHAINCODELISTENADDRESS=127.0.0.1:$((P+1)) \
   CORE_PEER_GOSSIP_BOOTSTRAP=127.0.0.1:$P CORE_PEER_GOSSIP_EXTERNALENDPOINT=127.0.0.1:$P CORE_PEER_LOCALMSPID=Org${o}MSP \
   CORE_PEER_MSPCONFIGPATH=$D/msp CORE_PEER_TLS_ENABLED=true CORE_PEER_TLS_CERT_FILE=$D/tls/server.crt \
   CORE_PEER_TLS_KEY_FILE=$D/tls/server.key CORE_PEER_TLS_ROOTCERT_FILE=$D/tls/ca.crt CORE_PEER_FILESYSTEMPATH=$N/data/peer$o \
   CORE_OPERATIONS_LISTENADDRESS=127.0.0.1:$((9440+o)) CORE_METRICS_PROVIDER=prometheus CORE_VM_ENDPOINT= \
   CORE_CHAINCODE_EXTERNALBUILDERS="[{\"name\":\"ccaas\",\"path\":\"$F/ccaas\"}]" \
   CORE_LEDGER_SNAPSHOTS_ROOTDIR=$N/data/peer$o/snapshots \
   nohup peer node start > $N/logs/peer$o.log 2>&1 &
done
sleep 4
for i in 1 2 3; do A=$((7053+(i-1)*100)); D=$OD/orderers/orderer$i.example.com
  osnadmin channel join --channelID fogchannel --config-block $N/data/fog.block -o 127.0.0.1:$A --ca-file $D/tls/ca.crt \
   --client-cert $D/tls/server.crt --client-key $D/tls/server.key >/dev/null
done
sleep 3
source $N/env.sh
for o in 1 2; do setorg $o; peer channel join -b $N/data/fog.block 2>&1 | tail -1; done
echo "network up (BatchTimeout=$BT, MaxMessageCount=$MMC)"
