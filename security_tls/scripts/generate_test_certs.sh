#!/usr/bin/env bash
set -euo pipefail
# Disposable test PKI only (ECDSA P-256). Never use these certificates in production.
HERE="$(cd "$(dirname "$0")/.." && pwd)"
CERT="$HERE/certs"
mkdir -p "$CERT"
cd "$CERT"
openssl ecparam -name prime256v1 -genkey -noout -out ca.key
openssl req -x509 -new -key ca.key -sha256 -days 7 -subj "/CN=SecureFog Test CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -out ca.crt
for NAME in server fog-client rogue-client; do
  openssl ecparam -name prime256v1 -genkey -noout -out "$NAME.key"
  openssl req -new -key "$NAME.key" -subj "/CN=$NAME" -out "$NAME.csr"
  if [ "$NAME" = "server" ]; then
    printf "subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n" > "$NAME.ext"
  else
    printf "extendedKeyUsage=clientAuth\n" > "$NAME.ext"
  fi
  openssl x509 -req -in "$NAME.csr" -CA ca.crt -CAkey ca.key -CAcreateserial -out "$NAME.crt" -days 7 -sha256 -extfile "$NAME.ext"
done
echo "Created disposable test certificates in $CERT"
