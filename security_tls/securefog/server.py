import argparse, json, os, socket, ssl, threading
from cryptography import x509
from .protocol import ReplayGuard, validate_packet, SecurityError

def serve(host, port, cert, key, ca, out_file, once=False, require_signature=False):
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version=ssl.TLSVersion.TLSv1_3
    context.maximum_version=ssl.TLSVersion.TLSv1_3
    context.verify_mode=ssl.CERT_REQUIRED
    context.load_cert_chain(certfile=cert,keyfile=key)
    context.load_verify_locations(cafile=ca)
    context.set_alpn_protocols(["http/1.1"])
    guard=ReplayGuard()
    stop=threading.Event()
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        sock.bind((host,port)); sock.listen(20); sock.settimeout(0.5)
        print(f"READY {host}:{port}",flush=True)
        handled=0
        while not stop.is_set():
            try: raw,addr=sock.accept()
            except socket.timeout:
                continue
            try:
                with context.wrap_socket(raw,server_side=True) as conn:
                    request=conn.makefile("rb")
                    try:
                        line=request.readline(65537)
                        if not line or len(line)>65536:
                            raise ValueError("invalid request frame")
                        packet=json.loads(line.decode("utf-8"))
                        public_key=None
                        if require_signature:
                            # the signature must verify under the certificate that
                            # this client presented in the TLS handshake
                            public_key=x509.load_der_x509_certificate(conn.getpeercert(binary_form=True)).public_key()
                        validate_packet(packet,guard,public_key=public_key,require_signature=require_signature)
                        record={
                            "status":"accepted",
                            "tls_version":conn.version(),
                            "cipher":conn.cipher()[0] if conn.cipher() else None,
                            "client_subject":str(conn.getpeercert().get("subject")),
                            "packet_id":packet["packet_id"],
                            "node_id":packet["node_id"],
                            "digest_sha512":packet["digest_sha512"],
                            "signature":packet.get("signature")
                        }
                        with open(out_file,"a",encoding="utf-8") as f:
                            f.write(json.dumps(record)+"\n")
                        conn.sendall(b'{"status":"accepted"}\n')
                    except (SecurityError, ValueError, json.JSONDecodeError) as exc:
                        # authenticated client, rejected packet: answer inside the TLS session
                        conn.sendall((json.dumps({"status":"rejected","reason":str(exc)})+"\n").encode())
                    finally:
                        request.close()
            except (ssl.SSLError, SecurityError, ValueError, json.JSONDecodeError, OSError) as exc:
                try:
                    raw.sendall((json.dumps({"status":"rejected","reason":str(exc)})+"\n").encode())
                except Exception: pass
            finally:
                handled+=1
                if once and handled>=1: break

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--host",default="127.0.0.1")
    p.add_argument("--port",type=int,default=9443)
    p.add_argument("--cert",required=True);p.add_argument("--key",required=True);p.add_argument("--ca",required=True)
    p.add_argument("--out",default="accepted_events.jsonl")
    p.add_argument("--require-signature",action="store_true",
                   help="accept a packet only if it carries a valid device signature")
    a=p.parse_args()
    serve(a.host,a.port,a.cert,a.key,a.ca,a.out,require_signature=a.require_signature)
