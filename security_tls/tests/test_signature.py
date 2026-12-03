"""Device-signature tests (added 3 December 2026).

The unkeyed SHA-512 digest only detects accidental or naive modification: an
active attacker can change a packet and recompute the digest. The device
therefore signs the digest with the private key of its certificate (ECDSA
P-256), and the fog node verifies the signature against the certificate that
the device presented in the TLS handshake. This gives non-repudiation for
recorded data.

The integration tests also check what the manuscript states about the channel:
TLS 1.3, the cipher suite TLS_AES_128_GCM_SHA256 and ECDSA P-256 certificates.
"""
import hashlib, json, os, pathlib, shutil, socket, ssl, subprocess, sys, tempfile, time, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from securefog.protocol import (ReplayGuard, SecurityError, canonical_payload, make_packet,
                                sign_packet, validate_packet)


class SignatureUnitTests(unittest.TestCase):
    def setUp(self):
        self.device = ec.generate_private_key(ec.SECP256R1())
        self.other = ec.generate_private_key(ec.SECP256R1())
        self.now = int(time.time())

    def packet(self, packet_id):
        return make_packet(packet_id, "fog-1", "TASK_RESULT", "SUCCESS", "offchain:x", self.now)

    def test_signed_packet_accepted(self):
        p = sign_packet(self.packet("s1"), self.device)
        validate_packet(p, ReplayGuard(), self.now, public_key=self.device.public_key())

    def test_signature_from_another_key_rejected(self):
        p = sign_packet(self.packet("s2"), self.other)
        with self.assertRaises(SecurityError):
            validate_packet(p, ReplayGuard(), self.now, public_key=self.device.public_key())

    def test_missing_signature_rejected(self):
        with self.assertRaises(SecurityError):
            validate_packet(self.packet("s3"), ReplayGuard(), self.now, public_key=self.device.public_key())

    def test_recomputed_digest_does_not_defeat_signature(self):
        # The attacker changes the outcome and recomputes the unkeyed digest, so
        # the digest check passes. The signature check must still fail.
        p = sign_packet(self.packet("s4"), self.device)
        p["outcome"] = "FAILURE"
        p["digest_sha512"] = hashlib.sha512(canonical_payload(p)).hexdigest()
        with self.assertRaises(SecurityError) as caught:
            validate_packet(p, ReplayGuard(), self.now, public_key=self.device.public_key())
        self.assertIn("signature", str(caught.exception))


class SignedTLSIntegrationTests(unittest.TestCase):
    PORT = 19444

    @classmethod
    def setUpClass(cls):
        if not shutil.which("openssl"):
            raise unittest.SkipTest("OpenSSL CLI is required")
        subprocess.run(["bash", str(ROOT / "scripts/generate_test_certs.sh")], check=True, cwd=ROOT,
                       capture_output=True)
        cls.certs = ROOT / "certs"
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = pathlib.Path(cls.tmp.name) / "accepted.jsonl"
        # The server is restricted to TLS_AES_128_GCM_SHA256 through its OpenSSL
        # configuration, so that suite is negotiated whatever the client offers.
        env = dict(os.environ, OPENSSL_CONF=str(ROOT / "config/openssl_tls13.cnf"))
        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "securefog.server", "--cert", str(cls.certs / "server.crt"),
             "--key", str(cls.certs / "server.key"), "--ca", str(cls.certs / "ca.crt"),
             "--out", str(cls.out), "--port", str(cls.PORT), "--require-signature"],
            cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for _ in range(60):
            try:
                with socket.create_connection(("127.0.0.1", cls.PORT), timeout=.1):
                    break
            except OSError:
                time.sleep(.1)
        else:
            raise RuntimeError("TLS server did not start")

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "proc", None):
            cls.proc.terminate()
            try:
                cls.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.proc.kill()
        if getattr(cls, "tmp", None):
            cls.tmp.cleanup()

    def key(self, name):
        return serialization.load_pem_private_key((self.certs / f"{name}.key").read_bytes(), password=None)

    def send(self, packet):
        ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile=str(self.certs / "ca.crt"))
        ctx.minimum_version = ssl.TLSVersion.TLSv1_3
        ctx.maximum_version = ssl.TLSVersion.TLSv1_3
        ctx.load_cert_chain(str(self.certs / "fog-client.crt"), str(self.certs / "fog-client.key"))
        with socket.create_connection(("127.0.0.1", self.PORT), timeout=3) as raw:
            with ctx.wrap_socket(raw, server_hostname="localhost") as conn:
                conn.sendall((json.dumps(packet) + "\n").encode())
                response = json.loads(conn.makefile("rb").readline())
                return conn.version(), conn.cipher()[0], response

    def accepted_log(self):
        time.sleep(0.2)
        if not self.out.exists():
            return []
        return [json.loads(line) for line in self.out.read_text(encoding="utf-8").splitlines()]

    def test_signed_packet_accepted_over_mutual_tls(self):
        device_key = self.key("fog-client")
        self.assertIsInstance(device_key, ec.EllipticCurvePrivateKey)
        self.assertEqual(device_key.curve.name, "secp256r1")  # ECDSA P-256 certificate key
        p = sign_packet(make_packet("sig-valid-1", "fog-01", "TASK_RESULT", "SUCCESS", "offchain://task/1"),
                        device_key)
        version, cipher, response = self.send(p)
        self.assertEqual(version, "TLSv1.3")
        self.assertEqual(cipher, "TLS_AES_128_GCM_SHA256")
        self.assertEqual(response["status"], "accepted")
        # the audit record keeps the digest and the signature with the event
        records = [r for r in self.accepted_log() if r["packet_id"] == "sig-valid-1"]
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["signature"], p["signature"])
        self.assertEqual(records[0]["digest_sha512"], p["digest_sha512"])

    def test_packet_signed_with_another_key_rejected(self):
        # The TLS session is authenticated with the trusted client certificate,
        # but the packet is signed with a different private key.
        p = sign_packet(make_packet("sig-forged-1", "fog-01", "TASK_RESULT", "SUCCESS", "offchain://task/2"),
                        self.key("rogue-client"))
        _, _, response = self.send(p)
        self.assertEqual(response["status"], "rejected")
        self.assertFalse([r for r in self.accepted_log() if r["packet_id"] == "sig-forged-1"])


if __name__ == "__main__":
    unittest.main()
