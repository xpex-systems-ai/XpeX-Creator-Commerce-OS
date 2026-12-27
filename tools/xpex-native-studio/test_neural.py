import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import neural as n
class TestNeural(unittest.TestCase):
    def test_no_rights(self):
        with self.assertRaises(ValueError):n.validate_request("wan-t2v-1.3b",{"prompt":"test"})
    def test_bad_inputs(self):
        for req in ({"prompt":"ok","rights_confirmed":True,"image":"../secret.png","audio":"voice.wav"},{"prompt":"ok","rights_confirmed":True,"image":"https://a.png","audio":"voice.wav"},{"prompt":"ok","rights_confirmed":True,"image":"a.png","audio":"voice.wav","frames":81}):
            with self.assertRaises(ValueError):n.validate_request("wan-s2v-14b",req)
        with self.assertRaises(ValueError):n.validate_request("wan-t2v-1.3b",{"prompt":"ok","rights_confirmed":True,"frames":999})
    def test_gate_missing_hardware(self):
        hw={"ram_mib":1000,"cuda_devices":[],"network_namespace_available":False,"ffmpeg":True,"free_disk_bytes":10**9}
        with tempfile.TemporaryDirectory() as t,patch.object(n,"ROOT",Path(t)):
            r=n.gate("wan-t2v-1.3b",hw)
            self.assertEqual(r["status"],"blocked");self.assertTrue(any("GPU" in x for x in r["reasons"]))
    def test_integrity_and_unlisted(self):
        with tempfile.TemporaryDirectory() as t,patch.object(n,"ROOT",Path(t)):
            mid="wan-t2v-1.3b";base,weights,_,receipt=n.layout(mid);weights.mkdir(parents=True)
            (weights/"model_index.json").write_text("{}");(weights/"a.safetensors").write_bytes(b"test fixture not real weights")
            a={"model":n.MODELS[mid]["model"],"license":"Apache-2.0","commercial_reviewed":True,"dependency_licenses_reviewed":True,"operator_approved":True,"model_revision":"a"*40,"files":{x.relative_to(base).as_posix():n.sha(x) for x in weights.iterdir()}}
            receipt.write_text(json.dumps(a));self.assertEqual(n.validate_manifest(mid,True)["model_revision"],"a"*40)
            (weights/"a.safetensors").write_bytes(b"tampered")
            with self.assertRaisesRegex(n.Blocked,"Hash divergente"):n.validate_manifest(mid,True)
            (weights/"unlisted.py").write_text("bad")
            with self.assertRaisesRegex(n.Blocked,"inventariados"):n.validate_manifest(mid,True)
    def test_s2v_command(self):
        mid="wan-s2v-14b";spec=n.validate_request(mid,{"prompt":"original","rights_confirmed":True,"image":"face.png","audio":"voice.wav"})
        cmd=n.command(mid,spec,Path("/tmp/proof"),0,(Path("/tmp/face.png"),Path("/tmp/voice.wav"),2))
        self.assertIn("s2v-14B",cmd);self.assertNotIn("--enable_tts",cmd);self.assertNotIn("--use_prompt_extend",cmd)
    def test_no_render_when_blocked(self):
        with tempfile.TemporaryDirectory() as t,patch.object(n,"gate",return_value={"status":"blocked","reasons":["GPU"]}):
            out=Path(t)/"result"
            with self.assertRaises(n.Blocked):n.render("wan-t2v-1.3b",{"prompt":"original","rights_confirmed":True},out)
            self.assertFalse(out.exists())
if __name__=="__main__":unittest.main()
