import sys,unittest,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'sentinel/scripts'))
from discovery import Discovery,config_aliases,resolve_import
from deep_audit import DeepAudit
from route_graph import route_operations
from comparison import compare
class RouteGraphTests(unittest.TestCase):
    def test_alias_and_multiline(self):
        d=Discovery()
        d.inspect('src/app/page.tsx',"import {\n  x,\n  y\n} from '@/lib/shared';")
        d.inspect('src/lib/shared.ts','export const x=1;')
        aliases=config_aliases({'compilerOptions':{'paths':{'@/*':['./src/*'],'bad/*':['../*']}}})
        edges=d.finalize({'next'},aliases)['local_import_edges']
        self.assertEqual(edges[0]['target'],'src/lib/shared.ts')
        self.assertIsNone(resolve_import('src/a.ts','@/../outside',{'outside.ts'},aliases))
        self.assertEqual(len(aliases),1)
    def test_graph_deduplicates_cycles(self):
        inv={'coverage_candidates':[{'path':'a','candidate_id':'A','pattern':'/'}],'local_import_edges':[{'path':a,'target':b} for a,b in [('a','b'),('a','c'),('b','c'),('c','a')]]}
        graph=route_operations(inv,{'a':{'read':1},'c':{'read':2}})['routes'][0]
        self.assertEqual(graph['reachable_counts'],{'read':3})
        self.assertEqual(graph['reachable_files'],3)
        self.assertTrue(route_operations(inv,{},max_nodes=1)['routes'][0]['truncated'])
    def test_repeats_target_sensitive_and_no_batch_noise(self):
        d=DeepAudit()
        d.inspect('x.ts','''const x=adminDb.collection("a").get();
const y=adminDb.collection("a").get();
const z=adminDb.collection("b").get();
adminDb.batch(); adminDb.batch();''')
        repeats=d.finalize({})['repeated_expression_candidates']
        self.assertEqual(len(repeats),1)
        self.assertEqual(repeats[0]['lines'],[1,2])
    def test_comparison_preserves_old_and_refuses_cross_engine_delta(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); old=root/'20260101T000000Z-aaaaaaaa'; report=old/'report-aaaaaaaa'; report.mkdir(parents=True)
            inv={'fingerprint':'x','engine_version':'old'}
            (old/'inventory.json').write_text(json.dumps(inv))
            score={'fingerprint':'x','overall':80,'coverage':100,'verdict':'GO CANDIDATE'}
            (report/'scores.json').write_text(json.dumps(score))
            (report/'findings.json').write_text(json.dumps({'fingerprint':'x','checks':[{'id':'A','status':'FAIL'}]}))
            (report/'dashboard.html').write_text('old')
            out=root/'20260102T000000Z-bbbbbbbb'/'report-bbbbbbbb'; (out/'reports').mkdir(parents=True)
            data=compare(out,{**inv,'engine_version':'new'},score,[{'id':'A','status':'NOT_VERIFIED'}])
            self.assertFalse(data['score_comparable'])
            self.assertNotIn('health_delta',data)
            self.assertEqual(data['status_changes'][0]['after'],'NOT_VERIFIED')
            self.assertEqual((report/'dashboard.html').read_text(),'old')
if __name__=='__main__': unittest.main()
