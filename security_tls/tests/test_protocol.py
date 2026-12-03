import sys, pathlib, unittest, time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from securefog.protocol import make_packet, validate_packet, ReplayGuard, SecurityError

class ProtocolTests(unittest.TestCase):
    def test_valid_packet(self):
        now=int(time.time()); p=make_packet("p1","fog-1","TASK_RESULT","SUCCESS","offchain:x",now)
        validate_packet(p,ReplayGuard(),now)

    def test_tampered_payload_rejected(self):
        now=int(time.time()); p=make_packet("p2","fog-1","TASK_RESULT","SUCCESS","offchain:x",now)
        p["outcome"]="FAILURE"
        with self.assertRaises(SecurityError): validate_packet(p,ReplayGuard(),now)

    def test_replay_rejected(self):
        now=int(time.time()); p=make_packet("p3","fog-1","TASK_RESULT","SUCCESS","offchain:x",now)
        g=ReplayGuard(); validate_packet(p,g,now)
        with self.assertRaises(SecurityError): validate_packet(p,g,now)

    def test_stale_packet_rejected(self):
        now=int(time.time()); p=make_packet("p4","fog-1","TASK_RESULT","SUCCESS","offchain:x",now-100)
        with self.assertRaises(SecurityError): validate_packet(p,ReplayGuard(30),now)

    def test_schema_rejected(self):
        now=int(time.time()); p=make_packet("p5","fog-1","TASK_RESULT","SUCCESS","offchain:x",now)
        p["unexpected"]="field"
        with self.assertRaises(SecurityError): validate_packet(p,ReplayGuard(),now)

if __name__=="__main__": unittest.main()
