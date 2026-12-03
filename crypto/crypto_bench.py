"""Micro-benchmark of the cryptographic operations of the revised protocol.
Mutually authenticated TLS 1.3 (ECDSA P-256 certificates, TLS_AES_128_GCM_SHA256),
record protection, SHA-512 digest, ECDSA P-256 sign/verify, ECDHE.
Uses OpenSSL through Python's ssl module and the `cryptography` package."""
import os, ssl, time, json, platform, statistics, datetime, tempfile
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def mkcert(name, ca_key=None, ca_cert=None):
    k = ec.generate_private_key(ec.SECP256R1())
    subj = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = datetime.datetime.now(datetime.timezone.utc)
    b = (x509.CertificateBuilder().subject_name(subj)
         .issuer_name(ca_cert.subject if ca_cert else subj).public_key(k.public_key())
         .serial_number(x509.random_serial_number()).not_valid_before(now)
         .not_valid_after(now + datetime.timedelta(days=1)))
    if ca_cert is None:
        b = b.add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
    else:
        b = b.add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False)
    c = b.sign(ca_key or k, hashes.SHA256())
    return k, c

def pem(d, name, obj):
    p = os.path.join(d, name)
    with open(p, 'wb') as f:
        if isinstance(obj, x509.Certificate):
            f.write(obj.public_bytes(serialization.Encoding.PEM))
        else:
            f.write(obj.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return p

def timeit(fn, n):
    xs = []
    for _ in range(n):
        t = time.perf_counter(); fn(); xs.append(time.perf_counter() - t)
    return statistics.median(xs) * 1e6, statistics.mean(xs) * 1e6  # microseconds

def main():
    d = tempfile.mkdtemp()
    cak, cac = mkcert('Fabric-CA')
    sk, sc = mkcert('fog-node', cak, cac)
    dk, dc = mkcert('iot-device', cak, cac)
    ca = pem(d, 'ca.pem', cac)
    srv = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); srv.minimum_version = ssl.TLSVersion.TLSv1_3
    srv.load_cert_chain(pem(d, 's.pem', sc), pem(d, 's.key', sk)); srv.load_verify_locations(ca)
    srv.verify_mode = ssl.CERT_REQUIRED  # mutual authentication
    cli = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); cli.minimum_version = ssl.TLSVersion.TLSv1_3
    cli.load_cert_chain(pem(d, 'c.pem', dc), pem(d, 'c.key', dk)); cli.load_verify_locations(ca)
    for c in (srv, cli):
        c.set_ciphersuites('TLS_AES_128_GCM_SHA256') if hasattr(c, 'set_ciphersuites') else None
    def handshake():
        si, so, ci, co = ssl.MemoryBIO(), ssl.MemoryBIO(), ssl.MemoryBIO(), ssl.MemoryBIO()
        s = srv.wrap_bio(si, so, server_side=True); c = cli.wrap_bio(ci, co, server_hostname='fog-node')
        for _ in range(10):
            for o, peer_in in ((c, si), (s, ci)):
                try:
                    o.do_handshake()
                except ssl.SSLWantReadError:
                    pass
                out = (co if o is c else so).read()
                if out:
                    peer_in.write(out)
            if c.version() and s.version():
                try:
                    s.do_handshake(); c.do_handshake()
                    break
                except ssl.SSLWantReadError:
                    continue
        return c, s
    c, s = handshake()
    info = dict(tls_version=c.version(), cipher=c.cipher()[0])
    res = {}
    res['tls13_mutual_handshake_us'] = timeit(handshake, 300)
    key = AESGCM.generate_key(128); g = AESGCM(key)
    for size in (256, 1024, 4096, 65536):
        msg = os.urandom(size)
        res[f'aes128gcm_seal_{size}B_us'] = timeit(lambda: g.encrypt(os.urandom(12), msg, b'hdr'), 5000)
    msg = os.urandom(1024)
    def sha():
        h = hashes.Hash(hashes.SHA512()); h.update(msg); h.finalize()
    res['sha512_1KB_us'] = timeit(sha, 5000)
    sig = dk.sign(msg, ec.ECDSA(hashes.SHA256()))
    res['ecdsa_p256_sign_us'] = timeit(lambda: dk.sign(msg, ec.ECDSA(hashes.SHA256())), 3000)
    res['ecdsa_p256_verify_us'] = timeit(lambda: dk.public_key().verify(sig, msg, ec.ECDSA(hashes.SHA256())), 3000)
    a = ec.generate_private_key(ec.SECP256R1()); b = ec.generate_private_key(ec.SECP256R1()).public_key()
    res['ecdhe_p256_keygen_plus_exchange_us'] = timeit(lambda: ec.generate_private_key(ec.SECP256R1()).exchange(ec.ECDH(), b), 3000)
    xb = x25519.X25519PrivateKey.generate().public_key()
    res['ecdhe_x25519_keygen_plus_exchange_us'] = timeit(lambda: x25519.X25519PrivateKey.generate().exchange(xb), 3000)
    meta = dict(info, platform=platform.platform(), machine=platform.machine(), processor=platform.processor(),
                openssl=ssl.OPENSSL_VERSION, python=platform.python_version(), cpu_count=os.cpu_count())
    print(json.dumps(dict(meta=meta, median_mean_us=res), indent=1))

if __name__ == '__main__':
    main()
