import tempfile, unittest, wave, struct
from pathlib import Path
from engine import validate, audio_envelope, capabilities
class Tests(unittest.TestCase):
    def test_manifest(self):
        self.assertEqual(validate({})['fps'],8)
        self.assertEqual(validate({'seconds':60,'quality':'standard'})['height'],960)
    def test_reject(self):
        for p in ({'seconds':True},{'seconds':61},{'seconds':6},{'accent':'../bad'},{'quality':'neural'},{'framing':'file'},{'path':'/etc/passwd'}):
            with self.subTest(p=p),self.assertRaises(ValueError):validate(p)
    def test_audio(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'voice.wav'
            with wave.open(str(p),'wb') as w:w.setparams((1,2,8000,0,'NONE','not compressed'));w.writeframes(struct.pack('<8000h',*([0]*4000+[12000]*4000)))
            a=audio_envelope(p,4,4);self.assertEqual(a[:2],[0,0]);self.assertEqual(a[2:],[1,1])
    def test_neural_is_not_enabled(self):
        self.assertFalse(capabilities()['neural_video']);self.assertFalse(capabilities()['external_api'])
if __name__=='__main__':unittest.main()
