import importlib.util
from pathlib import Path
from unittest.mock import patch
import io
import json
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('registry',ROOT/'scripts/clawhub.py')
registry=importlib.util.module_from_spec(spec)
spec.loader.exec_module(registry)


class RegistryScan(unittest.TestCase):
    def setUp(self):
        self.sample=json.loads((ROOT/'data/clawhub.json').read_text())[0]
        self.sample['registry_scan']={'status':'suspicious','warnings':True,'checked':'2026-01-01'}
        self.sample['caution']='Review the instructions.'

    def test_flagged_reference_has_no_installation_link(self):
        page=registry.render([self.sample],[])
        published,held=page.split('## Flagged releases')
        self.assertNotIn(self.sample['name'],published)
        self.assertNotIn('/file?path=',held)
        self.assertIn(self.sample['caution'],held)

    def test_flag_requires_caution(self):
        self.sample.pop('caution')
        with self.assertRaisesRegex(ValueError,'caution'):
            registry.render([self.sample],[])

    def test_changed_scan_requests_review(self):
        body={'version':{'security':{'status':'clean','hasWarnings':False}}}
        with patch.object(registry,'urlopen',side_effect=[io.BytesIO(json.dumps(body).encode()),io.BytesIO(b'')]):
            with self.assertRaisesRegex(ValueError,'changed scan'):
                registry.verify_release(self.sample,'local','local')
