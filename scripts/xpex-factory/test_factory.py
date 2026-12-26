import unittest, json
from pathlib import Path
from factory_runner import validate
class FactoryTests(unittest.TestCase):
    def setUp(self): self.manifest=json.loads(Path(__file__).with_name('sample.json').read_text())
    def test_valid(self): self.assertEqual(validate(self.manifest)['shape'],'diamond')
    def test_boundaries(self):
        for value in (0,61,True,'1',1.5):
            with self.subTest(value=value),self.assertRaises(ValueError): validate(dict(self.manifest,duration=value))
        for value in (1,60): self.assertEqual(validate(dict(self.manifest,duration=value))['duration'],value)
    def test_bad_manifest(self):
        for field,value in [('shape','../../x'),('color','red'),('publication','published'),('title','x'*81),('narration','x'*1501),('schema','bad')]:
            with self.subTest(field=field),self.assertRaises(ValueError): validate(dict(self.manifest,**{field:value}))
    def test_extra_fields_removed(self):
        self.assertNotIn('command',validate(dict(self.manifest,command='untrusted')))
if __name__=='__main__': unittest.main()
