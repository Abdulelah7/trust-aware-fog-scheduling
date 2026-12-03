import argparse, json, socket, ssl
from .protocol import make_packet

def send(host,port,cert,key,ca,packet):
    ctx=ssl.create_default_context(ssl.Purpose.SERVER_AUTH,cafile=ca)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_3
    ctx.maximum_version=ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(certfile=cert,keyfile=key)
    with socket.create_connection((host,port),timeout=5) as raw:
        with ctx.wrap_socket(raw,server_hostname="localhost") as conn:
            conn.sendall((json.dumps(packet,separators=(",",":"))+"\n").encode())
            response=conn.makefile("rb").readline(65537)
            return {"tls_version":conn.version(),"cipher":conn.cipher()[0],"response":json.loads(response)}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("cert","key","ca"): p.add_argument("--"+name,required=True)
    p.add_argument("--host",default="127.0.0.1");p.add_argument("--port",type=int,default=9443)
    p.add_argument("--packet-id",default="pkt-001")
    a=p.parse_args()
    packet=make_packet(a.packet_id,"fog-01","TASK_RESULT","SUCCESS","offchain://task/001")
    print(json.dumps(send(a.host,a.port,a.cert,a.key,a.ca,packet),indent=2))
