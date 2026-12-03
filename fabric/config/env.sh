F=${FABRIC_HOME:-$HOME/fabric}; N=$F/net; O=$N/organizations
export PATH=$F/bin:$PATH FABRIC_CFG_PATH=$F/config CORE_PEER_TLS_ENABLED=true
ORDERER_CA=$O/ordererOrganizations/example.com/orderers/orderer1.example.com/tls/ca.crt
setorg(){ local o=$1; export CORE_PEER_LOCALMSPID=Org${o}MSP CORE_PEER_ADDRESS=127.0.0.1:$((7051+(o-1)*2000)) \
  CORE_PEER_TLS_ROOTCERT_FILE=$O/peerOrganizations/org$o.example.com/peers/peer0.org$o.example.com/tls/ca.crt \
  CORE_PEER_MSPCONFIGPATH=$O/peerOrganizations/org$o.example.com/users/Admin@org$o.example.com/msp; }
