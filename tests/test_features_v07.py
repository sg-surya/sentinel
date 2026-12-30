import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'sentinel/scripts'))
from features import Features, estimated_token_cost

class FeatureTests(unittest.TestCase):
    def test_review_cues(self):
        f=Features();f.inspect('app.ts','// TODO implement\nfetch("https://example.com?key=PRIVATE");\nif(response.ok) {}')
        r=f.finalize({})
        self.assertEqual(r['counts']['placeholder_candidate'],1)
        self.assertEqual(r['counts']['response_validation_marker'],1)
        self.assertNotIn('PRIVATE',json.dumps(r))
    def test_cost(self):
        self.assertEqual(estimated_token_cost(1000,1000,500,2,4),Decimal(4))
        for n in [-1,'NaN','Infinity',1.5,'bad']:
            with self.assertRaises(ValueError): estimated_token_cost(n,1,1,1,1)
