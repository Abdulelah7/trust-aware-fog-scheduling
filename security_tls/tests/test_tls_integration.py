import json, os, pathlib, socket, ssl, subprocess, sys, tempfile, time, unittest, shutil
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from securefog.protocol import make_packet

class TLSIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("openssl"):
            raise unittest.SkipTest("OpenSSL CLI is required")
        cls.tmp=tempfile.TemporaryDirectory()
        cls.certdir=pathlib.Path(cls.tmp.name)
        subprocess.run(["bash",str(ROOT/"scripts/generate_test_certs.sh")],check=True,cwd=ROOT)
        # cert generator writes into project certs; use that test-only directory.
        cls.certs=ROOT/"certs"
        cls.out=cls.certdir/"accepted.jsonl"
        cls.proc=subprocess.Popen([
            sys.executable,"-m","securefog.server","--cert",str(cls.certs/"server.crt"),
            "--key",str(cls.certs/"server.key"),"--ca",str(cls.certs/"ca.crt"),
            "--out",str(cls.out),"--port","19443"
        ],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        for _ in range(60):
            try:
                with socket.create_connection(("127.0.0.1",19443),timeout=.1): break
            except OSError: time.sleep(.1)
        else: raise RuntimeError("TLS server did not start")

    @classmethod
    def tearDownClass(cls):
        if getattr(cls,"proc",None):
            cls.proc.terminate()
            try: cls.proc.wait(timeout=5)
            except subprocess.TimeoutExpired: cls.proc.kill()
        if getattr(cls,"tmp",None): cls.tmp.cleanup()

    def test_mutual_tls_tls13_valid_client(self):
        ctx=ssl.create_default_context(ssl.Purpose.SERVER_AUTH,cafile=str(self.certs/"ca.crt"))
        ctx.minimum_version=ssl.TLSVersion.TLSv1_3;ctx.maximum_version=ssl.TLSVersion.TLSv1_3
        ctx.load_cert_chain(str(self.certs/"fog-client.crt"),str(self.certs/"fog-client.key"))
        p=make_packet("tls-valid-1","fog-01","TASK_RESULT","SUCCESS","offchain://task/1")
        with socket.create_connection(("127.0.0.1",19443),timeout=3) as raw:
            with ctx.wrap_socket(raw,server_hostname="localhost") as conn:
                self.assertEqual(conn.version(),"TLSv1.3")
                conn.sendall((json.dumps(p)+"\n").encode())
                response=json.loads(conn.makefile("rb").readline())
                self.assertEqual(response["status"],"accepted")

    def test_untrusted_client_certificate_rejected(self):
        ctx=ssl.create_default_context(ssl.Purpose.SERVER_AUTH,cafile=str(self.certs/"ca.crt"))
        ctx.minimum_version=ssl.TLSVersion.TLSv1_3;ctx.maximum_version=ssl.TLSVersion.TLSv1_3
        ctx.load_cert_chain(str(self.certs/"rogue-client.crt"),str(self.certs/"rogue-client.key"))
        with socket.create_connection(("127.0.0.1",19443),timeout=3) as raw:
            rejected = False
            try:
                with ctx.wrap_socket(raw,server_hostname="localhost") as conn:
                    p=make_packet("rogue-client-packet","fog-rogue","TASK_RESULT","SUCCESS","offchain://rogue")
                    conn.sendall((json.dumps(p)+"\\n").encode())
                    try:
                        response=conn.makefile("rb").readline()
                        rejected = not response or json.loads(response).get("status") != "accepted"
                    except (ssl.SSLError, TimeoutError, OSError):
                        rejected = True
            except ssl.SSLError:
                rejected = True
            time.sleep(0.2)
            accepted_log = self.out.read_text(encoding="utf-8") if self.out.exists() else ""
            self.assertTrue(rejected or "rogue-client-packet" not in accepted_log,
                            "untrusted client certificate must not be accepted")
            self.assertNotIn("rogue-client-packet", accepted_log)

if __name__=="__main__": unittest.main()
