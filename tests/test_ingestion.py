"""Labeled synthetic fixtures only. No source-record business results."""
import csv,hashlib,json,tempfile,unittest
from pathlib import Path
from decimal import Decimal
import pyarrow as pa
import pyarrow.parquet as pq
from ingestion.pipeline import ingest,ContractError,InterruptedRun,mapping_lookup,LogicalDigest,atomic_json

class SyntheticIngestionTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(prefix='dunnhumby_synthetic_test_');self.root=Path(self.tmp.name)
  (self.root/'data/raw').mkdir(parents=True)
  self.fields=[{'name':'ID','type':'identifier','nullable':False},{'name':'QTY','type':'int64','nullable':False},{'name':'AMOUNT','type':'decimal128(38,24)','nullable':False,'preserve_source_text':True},{'name':'LABEL','type':'text','nullable':False}]
 def tearDown(self):self.tmp.cleanup()
 def source(self,rows,unique=True,header=None,text=None):
  p=self.root/'data/raw/items.csv'
  if text is None:
   with p.open('w',newline='') as f:
    w=csv.writer(f);w.writerow(header or ['ID','QTY','AMOUNT','LABEL']);w.writerows(rows)
  else:p.write_text(text)
  cfg={'contract_version':'synthetic-test-only','release_id':'synthetic_fixture','tables':{'items':{'file':'items.csv','sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size,'expected_rows':len(rows),'columns':self.fields,'unique_key':['ID'] if unique else [],'max_rows_per_file':1,'row_group_rows':1}}}
  cp=self.root/'contracts.json';cp.write_text(json.dumps(cfg));return cp
 def run_ingest(self,cp,**kwargs):return ingest(self.root,cp,**kwargs)
 def test_missing_source_column_rejected(self):
  cp=self.source([['001',1,'2.00']],header=['ID','QTY','AMOUNT'])
  with self.assertRaises(ContractError):self.run_ingest(cp)
 def test_unexpected_type_fails_without_publishing(self):
  cp=self.source([['001','not-int','2','x']])
  with self.assertRaises(ContractError):self.run_ingest(cp)
  self.assertFalse((self.root/'data/processed/synthetic_fixture/CURRENT.json').exists())
  self.assertTrue(list((self.root/'data/processed/synthetic_fixture/.staging').glob('*/FAILURE.json')))
 def test_duplicate_required_key_rejected(self):
  cp=self.source([['001',1,'2','a'],['001',2,'3','b']])
  with self.assertRaisesRegex(ContractError,'duplicate_required'):self.run_ingest(cp)
 def test_duplicate_rows_retained_when_key_not_unique(self):
  cp=self.source([['001',1,'2','a'],['001',1,'2','a']],unique=False)
  result=self.run_ingest(cp)
  self.assertEqual(result['manifest']['tables']['items']['statistics']['rows'],2)
 def test_malformed_csv_rejected(self):
  cp=self.source([[]],text='ID,QTY,AMOUNT,LABEL\n001,1,2,x,extra\n')
  with self.assertRaises((pa.ArrowException,ContractError)):self.run_ingest(cp)
 def test_multiline_identity_leading_zero_whitespace_and_precision(self):
  cp=self.source([['001',1,'6.938894E-18','a\nb'],['002',2,'2.00',' '],['003',3,'1.110223E-16','']])
  r=self.run_ingest(cp);gen=self.root/'data/processed/synthetic_fixture'/r['generation']
  tables=[pq.ParquetFile(p).read() for p in sorted((gen/'items').glob('*.parquet'))];t=pa.concat_tables(tables)
  self.assertEqual(t['ID'].to_pylist(),['001','002','003'])
  self.assertEqual(t['source_record_ordinal'].to_pylist(),[1,2,3])
  self.assertEqual(t['LABEL'].to_pylist(),['a\nb',' ',''])
  self.assertEqual(t['AMOUNT'][0].as_py(),Decimal('6.938894E-18'))
  self.assertEqual(t['AMOUNT_source_text'][0].as_py(),'6.938894E-18')
 def test_failure_recovery_and_no_append(self):
  cp=self.source([['001',1,'2','a'],['002',2,'3','b']]);base=self.run_ingest(cp)
  pointer=self.root/'data/processed/synthetic_fixture/CURRENT.json';before=pointer.read_bytes()
  with self.assertRaises(InterruptedRun):self.run_ingest(cp,rebuild=True,fail_after_batches=1)
  self.assertEqual(pointer.read_bytes(),before)
  r=self.run_ingest(cp,rebuild=True)
  self.assertEqual(r['manifest']['recovered_staging_runs'],1)
  self.assertTrue(r['manifest']['rerun_comparison']['logical_content_equal'])
  self.assertEqual(r['manifest']['tables']['items']['statistics']['rows'],2)
  reused=self.run_ingest(cp);self.assertEqual(reused['status'],'reused_verified')
 def test_stale_lock_and_abandoned_partial_recovered(self):
  cp=self.source([['001',1,'2','a']]);out=self.root/'data/processed/synthetic_fixture';(out/'.staging/abandoned').mkdir(parents=True)
  (out/'.ingest.lock').write_text(json.dumps({'pid':99999999}))
  r=self.run_ingest(cp);self.assertEqual(r['manifest']['recovered_staging_runs'],1)
  self.assertTrue((out/'.failed/abandoned').is_dir())
 def test_active_lock_not_stolen(self):
  import os
  cp=self.source([['001',1,'2','a']]);out=self.root/'data/processed/synthetic_fixture';out.mkdir(parents=True)
  (out/'.ingest.lock').write_text(json.dumps({'pid':os.getpid()}))
  with self.assertRaisesRegex(ContractError,'active_ingestion_lock'):self.run_ingest(cp)
 def test_mapping_fanout_rejected_and_count_preserved(self):
  products=[{'PRODUCT_ID':'001','DEPARTMENT':'D','COMMODITY_DESC':'C'}]
  row={'source_department':'D','source_commodity_desc':'C','primary_include':'True','department_collision':'False'}
  with self.assertRaisesRegex(ContractError,'duplicate_mapping'):mapping_lookup(products,[row,row])
  ids,ex,_=mapping_lookup(products,[row]);self.assertEqual(len(ids),len(products));self.assertFalse(ex[0].as_py())
 def test_digest_independent_of_batch_boundaries(self):
  b=pa.record_batch([pa.array(['01','',' ','a\nb']),pa.array([1,2,3,4],type=pa.int64()),pa.array([True,False,True,False])],names=['ID','n','flag'])
  a=LogicalDigest();a.update(b);c=LogicalDigest();c.update(b.slice(0,1));c.update(b.slice(1,2));c.update(b.slice(3,1));self.assertEqual(a.result(),c.result())
 def test_fingerprint_mutation_blocks_reuse(self):
  cp=self.source([['001',1,'2','a']]);self.run_ingest(cp)
  (self.root/'data/raw/items.csv').write_text('ID,QTY,AMOUNT,LABEL\n001,1,3,a\n')
  with self.assertRaisesRegex(ContractError,'fingerprint'):self.run_ingest(cp)
 def test_extra_decimal_precision_rejected_not_rounded(self):
  cp=self.source([['001',1,'0.0000000000000000000000001','a']])
  with self.assertRaises(ContractError):self.run_ingest(cp)
 def test_manifest_tampering_blocks_reuse(self):
  cp=self.source([['001',1,'2','a']]);r=self.run_ingest(cp)
  p=self.root/'data/processed/synthetic_fixture'/r['generation']/'run_manifest.json'
  p.write_text(p.read_text()+' ')
  with self.assertRaisesRegex(ContractError,'manifest_fingerprint'):self.run_ingest(cp)
 def test_invalid_state_code_rejected(self):
  self.fields[-1]['accepted_values']=['allowed']
  cp=self.source([['001',1,'2','unexpected']])
  with self.assertRaisesRegex(ContractError,'unexpected_state_code'):self.run_ingest(cp)

if __name__=='__main__':unittest.main()
