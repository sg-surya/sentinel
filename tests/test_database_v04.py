import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'sentinel/scripts'))
from database import Database
class DatabaseTests(unittest.TestCase):
    def test_schema_and_query_candidates(self):
        d=Database()
        d.inspect('migrations/001.sql',"""-- CREATE TABLE fake (x TEXT);
CREATE TABLE profiles (id UUID PRIMARY KEY, email TEXT NOT NULL UNIQUE, owner_id UUID REFERENCES users(id), CHECK (length(email)>2));
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
BEGIN;
COMMIT;""")
        d.inspect('src/db.ts','const rows=prisma.user.findMany({take: 10});\nawait db.transaction(fn)')
        d.inspect('schema.prisma','model User {\n id Int @id\n email String @unique\n @@index([email])\n}')
        out=d.finalize({})
        self.assertEqual([x['name'] for x in out['tables']],['profiles'])
        self.assertTrue(out['tables'][0]['columns'][0]['primary_key'])
        self.assertTrue(out['tables'][0]['columns'][1]['not_null'])
        self.assertTrue(out['tables'][0]['columns'][2]['references'])
        self.assertTrue(out['models'][0]['fields'][0]['id_marker'])
        self.assertEqual(out['metrics']['query_call_candidates'],2)
        self.assertIn('migrations/001.sql',out['migration_files'])
        self.assertEqual(out['control_markers'][0]['kind'],'rls-enable')
    def test_no_default_literal_output(self):
        d=Database();d.inspect('x.sql',"CREATE TABLE x (id TEXT DEFAULT 'DO_NOT_EXPORT');")
        self.assertNotIn('DO_NOT_EXPORT',str(d.finalize({})))
if __name__=='__main__': unittest.main()
