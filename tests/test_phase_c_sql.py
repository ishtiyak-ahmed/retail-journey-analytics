"""Tiny synthetic SQL fixtures only; no credentials or production data required."""
import unittest
from pathlib import Path
from decimal import Decimal
import duckdb

class PhaseCSyntheticSQLTests(unittest.TestCase):
 def setUp(self):self.c=duckdb.connect()
 def tearDown(self):self.c.close()
 def conserved(self,expected,actual):self.assertEqual(expected,actual,'grain/count conservation guard')
 def test_coupon_bridge_dedup_and_event_identity(self):
  self.c.execute("create table events as select * from (values(1,'C'),(2,'C')) t(event_id,coupon)")
  self.c.execute("create table bridge as select * from (values('C','P'),('C','P'),('C','Q')) t(coupon,product)")
  wrong=self.c.execute('select count(*) from events join bridge using(coupon)').fetchall()[0][0]
  with self.assertRaises(AssertionError):self.conserved(2,wrong)
  correct=self.c.execute('select count(*) from events e where exists(select 1 from bridge b where b.coupon=e.coupon)').fetchall()[0][0]
  self.conserved(2,correct)
 def test_promotion_resolution_preserves_amount(self):
  self.c.execute("create table lines as select * from (values(1,'P',cast('1.01' as decimal(18,2))),(2,'P',cast('2.02' as decimal(18,2)))) t(id,product,amount)")
  self.c.execute("create table states as select * from (values('P','0'),('P','A')) t(product,code)")
  wrong=self.c.execute('select count(*) from lines join states using(product)').fetchall()[0][0]
  with self.assertRaises(AssertionError):self.conserved(2,wrong)
  actual=self.c.execute('with resolved as(select product,list(distinct code) codes from states group by product) select count(*),sum(amount) from lines left join resolved using(product)').fetchall()[0]
  self.conserved(2,actual[0]);self.assertEqual(actual[1],Decimal('3.03'))
 def test_missing_is_not_explicit_zero(self):
  rows=self.c.execute("with lines as(select * from(values('known'),('missing')) t(p)), states as(select 'known' p,'0' code) select l.p,s.p is not null observed,case when s.p is not null then code!='0' end displayed from lines l left join states s using(p) order by l.p").fetchall()
  self.assertEqual(rows,[('known',True,False),('missing',False,None)])
  with self.assertRaises(AssertionError):self.assertIsNotNone(rows[1][2])
 def test_first_observation_precedes_eligibility(self):
  correct=self.c.execute('with days as(select * from(values(20),(100)) t(day)), ranked as(select *,row_number()over(order by day) rn from days) select count(*) from ranked where rn=1 and day>90').fetchall()[0][0]
  wrong=self.c.execute('with days as(select * from(values(20),(100)) t(day)), ranked as(select *,row_number()over(order by day) rn from days where day>90) select count(*) from ranked where rn=1').fetchall()[0][0]
  self.assertEqual(correct,0)
  with self.assertRaises(AssertionError):self.conserved(correct,wrong)
 def test_repeat_boundaries_strict_later_inclusive_60(self):
  flags=self.c.execute('select day,day>91 and day<=91+60 valid from(values(91),(92),(121),(151),(152)) t(day) order by day').fetchall()
  self.assertEqual(flags,[(91,False),(92,True),(121,True),(151,True),(152,False)])
 def test_next_and_any_nondiscounted_are_distinct(self):
  row=self.c.execute("with d as(select * from(values(91,true),(101,true),(115,false)) t(day,discounted)), w as(select *,lead(day)over(order by day) nd,lead(discounted)over(order by day) nf from d) select nd<=day+60 and not nf,exists(select 1 from d x where x.day>w.day and x.day<=w.day+60 and not x.discounted) from w where day=91").fetchall()[0]
  self.assertEqual(row,(False,True))
 def test_prior_activity_excludes_entry_and_future(self):
  n=self.c.execute('select count(*) from(values(0),(1),(90),(91),(120)) t(day) where day between 91-90 and 91-1').fetchall()[0][0];self.assertEqual(n,2)
 def test_future_activity_not_primary_filter(self):
  rows=self.c.execute('select entry from(values(91,1,100),(120,20,130)) t(entry,first_day,last_day) where entry>90 and entry<=651 and entry-first_day>=30').fetchall()
  self.assertEqual(len(rows),2)
 def test_duplicate_mapping_causes_guard_failure(self):
  self.c.execute("create table mappings as select * from(values('D','C','cat'),('D','C','cat'))t(department,commodity,category)")
  n=self.c.execute('select count(*) from(select department,commodity from mappings group by department,commodity having count(*)>1)').fetchall()[0][0]
  with self.assertRaises(AssertionError):self.assertEqual(n,0)
 def test_basket_consistency_guard(self):
  n=self.c.execute("select count(*) from(select b from(values('B','H1'),('B','H2')) t(b,h) group by b having count(distinct h)>1)").fetchall()[0][0]
  with self.assertRaises(AssertionError):self.assertEqual(n,0)
 def test_exact_decimal_not_float(self):
  value=self.c.execute("select cast('0.000000000000000006938894' as decimal(38,24))").fetchall()[0][0]
  self.assertEqual(value,Decimal('6.938894E-18'))
 def test_real_model_sql_bigquery_parse(self):
  # Exact audited model inventory, independent of the caller's working directory.
  import hashlib,json,jinja2,sqlglot
  root=Path(__file__).resolve().parents[1]
  inventory=json.loads((root/'warehouse/MODEL_INVENTORY.json').read_text())['models']
  expected={item['path']:item['sha256'] for item in inventory}
  self.assertEqual(len(inventory),len(expected),'Duplicate inventory entries')
  self.assertEqual(len(expected),28,'Audited model graph must remain complete')
  directory=root/'warehouse/models'
  actual={p.relative_to(directory).as_posix():p for p in directory.rglob('*.sql')}
  self.assertEqual(set(actual),set(expected),'Missing or unexpected staged model SQL')
  self.assertFalse(any((root/'warehouse/tests').glob('*.sql')),'Empirical assertions must remain excluded')
  env=jinja2.Environment(undefined=jinja2.StrictUndefined)
  env.globals.update(ref=lambda n:'`ci_project.analytics.'+n+'`',source=lambda s,n:'`ci_project.raw.'+n+'`',config=lambda **kw:'')
  for name,path in sorted(actual.items()):
   with self.subTest(model=name):
    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),expected[name],'Model differs from audited source')
    rendered=env.from_string(path.read_text()).render()
    statements=sqlglot.parse(rendered,read='bigquery')
    self.assertTrue(statements,name)
    self.assertTrue(all(statement is not None for statement in statements),name)

if __name__=='__main__':unittest.main()
