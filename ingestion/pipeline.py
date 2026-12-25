"""Local immutable-release CSV -> Parquet ingestion; no cloud or warehouse models.
Run: python -m ingestion.pipeline --root . [--rebuild]
"""
from __future__ import annotations
import argparse, csv, hashlib, json, os, resource, shutil, sys, time, uuid
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from pathlib import Path
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.parquet as pq
import duckdb

class ContractError(ValueError): pass
class InterruptedRun(RuntimeError): pass

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
    return h.hexdigest()

def atomic_json(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.tmp-'+uuid.uuid4().hex)
    with tmp.open('w') as f:
        json.dump(obj,f,indent=2,allow_nan=False,default=str);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)

def json_hash(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()

class LogicalDigest:
    """Chunk-independent typed-column digest, ordered by logical CSV record.
    String lengths and UTF-8 bytes are independent streaming components;
    fixed-width values use Arrow little-endian storage. Validity is explicit.
    """
    def __init__(self):self.fields={};self.rows=0
    def update(self,batch):
        self.rows+=batch.num_rows
        for field,arr in zip(batch.schema,batch.columns):
            if field.name not in self.fields:
                self.fields[field.name]={'type':str(field.type),'values':hashlib.sha256(),'lengths':hashlib.sha256(),'nulls':hashlib.sha256()}
            h=self.fields[field.name]
            h['nulls'].update(pc.cast(pc.is_null(arr),pa.int8()).to_numpy().tobytes())
            if pa.types.is_string(arr.type) or pa.types.is_large_string(arr.type):
                a=pc.cast(arr,pa.large_string());_,offset,data=a.buffers()
                offsets=np.frombuffer(offset,dtype='<i8',count=len(a)+1,offset=a.offset*8)
                h['lengths'].update(np.diff(offsets).astype('<i8').tobytes())
                if data is not None:h['values'].update(memoryview(data)[int(offsets[0]):int(offsets[-1])])
            else:
                a=pc.cast(arr,pa.int8()) if pa.types.is_boolean(arr.type) else arr
                width=a.type.bit_width//8
                h['values'].update(memoryview(a.buffers()[1])[a.offset*width:(a.offset+len(a))*width])
    def result(self):
        fields={name:{'type':h['type'],**{k:h[k].hexdigest() for k in ['values','lengths','nulls']}} for name,h in self.fields.items()}
        return {'rows':self.rows,'column_digests':fields,'logical_sha256':json_hash({'rows':self.rows,'columns':fields})}

class TableStats:
    def __init__(self):self.money={};self.flags={};self.empty={};self.whitespace={};self.rows=0
    def update(self,batch):
        self.rows+=batch.num_rows
        for f,a in zip(batch.schema,batch.columns):
            if pa.types.is_decimal(a.type):
                with localcontext() as context:
                    context.prec=80
                    self.money[f.name]=self.money.get(f.name,Decimal(0))+pc.sum(a).as_py()
            if f.name.startswith('dq_'):
                self.flags[f.name]=self.flags.get(f.name,0)+int(pc.sum(pc.cast(a,pa.int64())).as_py() or 0)
            if pa.types.is_string(a.type):
                self.empty[f.name]=self.empty.get(f.name,0)+int(pc.sum(pc.cast(pc.equal(a,''),pa.int64())).as_py() or 0)
                whitespace=pc.and_(pc.not_equal(a,''),pc.equal(pc.utf8_trim_whitespace(a),''))
                self.whitespace[f.name]=self.whitespace.get(f.name,0)+int(pc.sum(pc.cast(whitespace,pa.int64())).as_py() or 0)
    def result(self):return {'rows':self.rows,'exact_decimal_sums':{k:str(v) for k,v in self.money.items()},'anomaly_counts':self.flags,'empty_text_counts':self.empty,'whitespace_only_counts':self.whitespace}

def mapping_lookup(products,mapping):
    """Reject duplicate mapping pairs before joining, even identical duplicates."""
    rows={}
    for row in mapping:
        key=(row['source_department'],row['source_commodity_desc'])
        if key in rows:raise ContractError('duplicate_mapping_pair')
        rows[key]=row
    ids=[];excluded=[];collisions=[]
    for p in products:
        key=(p['DEPARTMENT'],p['COMMODITY_DESC'])
        if key not in rows:raise ContractError('unmapped_product_category')
        m=rows[key];ids.append(p['PRODUCT_ID'])
        excluded.append(str(m['primary_include']).lower()=='false')
        collisions.append(str(m['department_collision']).lower()=='true')
    if len(ids)!=len(set(ids)):raise ContractError('duplicate_product_key')
    return pa.array(ids),pa.array(excluded),pa.array(collisions)

def header_check(path,spec):
    try:
        with Path(path).open(encoding='utf-8',newline='') as f:header=next(csv.reader(f,strict=True))
    except (StopIteration,csv.Error) as e:raise ContractError('malformed_or_empty_header') from e
    expected=[f['name'] for f in spec['columns']]
    if header!=expected:raise ContractError('source_column_contract_mismatch')

def convert_batch(raw,spec,release_id,start,lookup=None,table_name=''):
    arrays=[];names=[]
    for f,a in zip(spec['columns'],raw.columns):
        name=f['name'];kind=f['type']
        if a.null_count:raise ContractError('unexpected_null:'+name)
        if kind in ('identifier','int64','decimal128(38,24)'):
            pattern={'identifier':r'^[0-9]+$','int64':r'^-?[0-9]+$','decimal128(38,24)':r'^-?[0-9]+(\.[0-9]+)?([Ee][+-]?[0-9]+)?$'}[kind]
            if not pc.all(pc.match_substring_regex(a,pattern)).as_py():raise ContractError('invalid_lexical_type:'+name)
        if 'accepted_values' in f and not pc.all(pc.is_in(a,value_set=pa.array(f['accepted_values']))).as_py():raise ContractError('unexpected_state_code:'+name)
        try:
            value=pc.cast(a,pa.int64(),safe=True) if kind=='int64' else (pc.cast(a,pa.decimal128(38,24),safe=True) if kind.startswith('decimal') else a)
        except pa.ArrowException as e:raise ContractError('parse_or_precision_error:'+name) from e
        arrays.append(value);names.append(name)
        if f.get('preserve_source_text'):arrays.append(a);names.append(name+'_source_text')
    n=raw.num_rows
    arrays += [pa.repeat(pa.scalar(release_id),n),pa.array(np.arange(start,start+n,dtype=np.int64))]
    names += ['release_id','source_record_ordinal']
    values=dict(zip(names,arrays))
    flags={}
    if table_name=='transaction_data':
        flags['dq_nonpositive_quantity']=pc.less_equal(values['QUANTITY'],0)
        flags['dq_zero_sales']=pc.equal(values['SALES_VALUE'],Decimal(0))
        flags['dq_positive_discount']=pc.or_(pc.or_(pc.greater(values['RETAIL_DISC'],Decimal(0)),pc.greater(values['COUPON_DISC'],Decimal(0))),pc.greater(values['COUPON_MATCH_DISC'],Decimal(0)))
        sci=[pc.match_substring_regex(values[c+'_source_text'],'[Ee]') for c in ['SALES_VALUE','RETAIL_DISC','COUPON_DISC','COUPON_MATCH_DISC']]
        flags['dq_scientific_amount']=pc.or_(pc.or_(sci[0],sci[1]),pc.or_(sci[2],sci[3]))
        if lookup is not None:
            ids,ex,coll=lookup;ix=pc.index_in(values['PRODUCT_ID'],value_set=ids)
            if ix.null_count:raise ContractError('unknown_transaction_product')
            flags['dq_excluded_category']=pc.take(ex,ix)
            flags['dq_department_collision']=pc.take(coll,ix)
    if table_name=='product':
        flags['dq_blank_category']=pc.equal(pc.utf8_trim_whitespace(values['COMMODITY_DESC']),'')
        flags['dq_blank_size']=pc.equal(pc.utf8_trim_whitespace(values['CURR_SIZE_OF_PRODUCT']),'')
    for name,a in flags.items():names.append(name);arrays.append(a)
    return pa.RecordBatch.from_arrays(arrays,schema=pa.schema([pa.field(n,a.type,nullable=False) for n,a in zip(names,arrays)]))

class PartWriter:
    def __init__(self,path,spec):
        self.path=path;path.mkdir(parents=True);self.spec=spec;self.writer=None;self.part=0;self.rows=0
    def write(self,batch):
        offset=0
        while offset<batch.num_rows:
            if self.writer is None:
                self.writer=pq.ParquetWriter(self.path/f'part-{self.part:05d}.parquet',batch.schema,compression='zstd',compression_level=3,use_dictionary=True,version='2.6')
                self.rows=0;self.part+=1
            count=min(batch.num_rows-offset,self.spec['max_rows_per_file']-self.rows)
            self.writer.write_batch(batch.slice(offset,count),row_group_size=self.spec['row_group_rows'])
            self.rows+=count;offset+=count
            if self.rows==self.spec['max_rows_per_file']:self.writer.close();self.writer=None
    def close(self):
        if self.writer is not None:self.writer.close();self.writer=None

def verify_parquet(table_dir,expected_digest=None,expected_stats=None):
    dig=LogicalDigest();stats=TableStats();expected=1;schema=None;files=[]
    for path in sorted(table_dir.glob('part-*.parquet')):
        pf=pq.ParquetFile(path)
        if schema is None:schema=pf.schema_arrow
        elif schema!=pf.schema_arrow:raise ContractError('inconsistent_parquet_schema')
        for b in pf.iter_batches(batch_size=131072):
            ords=b.column(b.schema.get_field_index('source_record_ordinal')).to_numpy()
            if not np.array_equal(ords,np.arange(expected,expected+len(ords))):raise ContractError('ordinal_gap_or_duplicate')
            expected+=len(ords);dig.update(b);stats.update(b)
        files.append({'file':path.name,'bytes':path.stat().st_size,'sha256':sha(path),'rows':pf.metadata.num_rows})
    if not files:raise ContractError('no_parquet_files')
    actual=dig.result();actual_stats=stats.result()
    if expected_digest is not None and actual!=expected_digest:raise ContractError('logical_content_reconciliation_failed')
    if expected_stats is not None and actual_stats!=expected_stats:raise ContractError('statistics_reconciliation_failed')
    return actual,actual_stats,files

def table_key_checks(con,path,key):
    if not key:return
    cols=','.join('"'+k+'"' for k in key)
    q=f"SELECT count(*) FROM (SELECT {cols},count(*) n FROM read_parquet('{path}/*.parquet') GROUP BY {cols} HAVING count(*)>1)"
    if con.execute(q).fetchall()[0][0]:raise ContractError('duplicate_required_unique_key')

def current_manifest(out,pointer):
    current=json.loads(pointer.read_text());generation=out/current['generation']
    if generation.resolve().parent!=(out/'generations').resolve():raise ContractError('invalid_generation_pointer')
    marker=json.loads((generation/'COMPLETE.json').read_text())
    fingerprint=sha(generation/'run_manifest.json')
    if fingerprint!=current['manifest_sha256'] or fingerprint!=marker['manifest_sha256']:
        raise ContractError('published_manifest_fingerprint_mismatch')
    prior=json.loads((generation/'run_manifest.json').read_text())
    if prior['status']!='complete' or marker['build_key']!=prior['build_key'] or current['build_key']!=prior['build_key']:
        raise ContractError('incomplete_or_inconsistent_generation')
    return current,generation,prior

def relationship_checks(stage):
    """Only validation: no warehouse tables or persistent SQL models."""
    required=['transaction_data','product','coupon','coupon_redempt','campaign_desc','campaign_table','causal_data','hh_demographic']
    if not all((stage/t).is_dir() for t in required):return {'scope':'synthetic_single_table_test'}
    c=duckdb.connect();c.execute("SET memory_limit='1GB'")
    for t in required:c.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{stage/t}/*.parquet')")
    relationships=[('transaction_product','transaction_data','product',['PRODUCT_ID']),('coupon_product','coupon','product',['PRODUCT_ID']),('promotion_product','causal_data','product',['PRODUCT_ID']),('coupon_campaign','coupon','campaign_desc',['CAMPAIGN']),('membership_campaign','campaign_table','campaign_desc',['CAMPAIGN']),('redemption_coupon_campaign','coupon_redempt','coupon',['COUPON_UPC','CAMPAIGN']),('redemption_recipient','coupon_redempt','campaign_table',['household_key','CAMPAIGN']),('demographic_household','hh_demographic','transaction_data',['household_key'])]
    out={}
    for name,left,right,keys in relationships:
        join=' AND '.join(f'a."{k}"=b."{k}"' for k in keys)
        n=c.execute(f'SELECT count(*) FROM {left} a ANTI JOIN {right} b ON {join}').fetchall()[0][0]
        out[name+'_unmatched']=n
        if n:raise ContractError('relationship_failed:'+name)
    # Exact decimal aggregates independently recalculated from Parquet in SQL.
    out['exact_amount_sums']={col:c.execute(f'SELECT sum("{col}")::VARCHAR FROM transaction_data').fetchall()[0][0] for col in ['SALES_VALUE','RETAIL_DISC','COUPON_DISC','COUPON_MATCH_DISC']}
    out['coupon_duplicate_triple_excess']=c.execute('SELECT sum(n-1) FROM (SELECT count(*) n FROM coupon GROUP BY COUPON_UPC,CAMPAIGN,PRODUCT_ID)').fetchall()[0][0]
    out['promotion_multi_state_keys']=c.execute('SELECT count(*) FROM (SELECT PRODUCT_ID,STORE_ID,WEEK_NO FROM causal_data GROUP BY ALL HAVING count(*)>1)').fetchall()[0][0]
    return out

class ReleaseLock:
    def __init__(self,path):self.path=path
    def __enter__(self):
        if self.path.exists():
            try:pid=json.loads(self.path.read_text())['pid'];os.kill(pid,0)
            except ProcessLookupError:self.path.unlink()
            except (ValueError,KeyError,json.JSONDecodeError):raise ContractError('unreadable_lock_manual_review_required')
            else:raise ContractError('active_ingestion_lock')
        fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,'w') as f:json.dump({'pid':os.getpid()},f);f.flush();os.fsync(f.fileno())
        return self
    def __exit__(self,*args):self.path.unlink(missing_ok=True)

def ingest(root,contracts_path=None,output=None,rebuild=False,fail_after_batches=None):
    root=Path(root).resolve();contracts_path=Path(contracts_path or root/'contracts/source_contracts.json')
    cfg=json.loads(contracts_path.read_text());release=cfg['release_id']
    out=Path(output or root/'data/processed')/release;out.mkdir(parents=True,exist_ok=True)
    raw=root/'data/raw';start=time.perf_counter();run=uuid.uuid4().hex;block_size=8*1024*1024
    code_sha=sha(Path(__file__));mapping=root/cfg['mapping_path'] if cfg.get('mapping_path') else None
    build_key=json_hash({'contract':sha(contracts_path),'pipeline':code_sha,'mapping':sha(mapping) if mapping else None,'pyarrow':pa.__version__,'block_size':block_size,'writer':'zstd3/parquet2.6'})
    pointer=out/'CURRENT.json'
    with ReleaseLock(out/'.ingest.lock'):
        for t,s in cfg['tables'].items():
            path=raw/s['file'];header_check(path,s)
            if sha(path)!=s['sha256'] or path.stat().st_size!=s['bytes']:raise ContractError('source_fingerprint_mismatch:'+t)
        archive_check={'scope':'fixture_no_official_manifest'}
        official=root/'audit_output/source_manifest.json'
        if official.exists():
            archive_check={}
            for f in json.loads(official.read_text())['files']:
                if sha(root/f['path'])!=f['sha256']:raise ContractError('official_asset_hash_mismatch')
                archive_check[f['path']]=True
        stage_parent=out/'.staging';stage_parent.mkdir(exist_ok=True)
        recovered=[]
        for old in sorted(stage_parent.iterdir()):
            dest=out/'.failed'/old.name;dest.parent.mkdir(exist_ok=True)
            old.rename(dest);recovered.append(old.name)
        if pointer.exists() and not rebuild:
            current,generation,prior=current_manifest(out,pointer)
            if prior['build_key']==build_key:
                for t,v in prior['tables'].items():
                    _,_,files=verify_parquet(generation/t,v['logical_content'],v['statistics'])
                    if files!=v['parquet_files']:raise ContractError('parquet_file_fingerprint_mismatch')
                return {'status':'reused_verified','generation':current['generation'],'build_key':build_key,'recovered_staging_runs':len(recovered),'elapsed_seconds':time.perf_counter()-start}
        stage=stage_parent/run;stage.mkdir()
        events=out/'.private_logs';events.mkdir(exist_ok=True)
        lookup=None
        if mapping:
            with (raw/'product.csv').open(newline='') as f:products=list(csv.DictReader(f))
            with mapping.open(newline='') as f:maps=list(csv.DictReader(f))
            lookup=mapping_lookup(products,maps)
        manifest={'release_id':release,'contract_version':cfg['contract_version'],'protocol_version':cfg.get('protocol_version'),'mapping_sha256':sha(mapping) if mapping else None,'build_key':build_key,'processed_at_utc':datetime.now(timezone.utc).isoformat(),'source_retrieval_time':'Not inferred from processing time; see preserved original source manifest.','source_assets_verified':archive_check,'tables':{},'recovered_staging_runs':len(recovered)}
        batches=0;t='preflight';ordinal=1
        try:
            for t,spec in cfg['tables'].items():
                print('INGEST',t,flush=True);ts=time.perf_counter();dig=LogicalDigest();stats=TableStats();ordinal=1
                reader=pacsv.open_csv(raw/spec['file'],read_options=pacsv.ReadOptions(block_size=block_size,use_threads=False),parse_options=pacsv.ParseOptions(newlines_in_values=True),convert_options=pacsv.ConvertOptions(column_types={f['name']:pa.string() for f in spec['columns']},null_values=[],strings_can_be_null=False))
                if reader.schema.names!=[f['name'] for f in spec['columns']]:raise ContractError('source_column_contract_mismatch')
                writer=PartWriter(stage/t,spec)
                try:
                    for rawbatch in reader:
                        batch=convert_batch(rawbatch,spec,release,ordinal,lookup,t)
                        writer.write(batch);dig.update(batch);stats.update(batch)
                        # Private anomaly index: source ordinals + reasons, no deletion.
                        flag_indices=[i for i,f in enumerate(batch.schema) if f.name.startswith('dq_')]
                        if flag_indices:
                            flagged=pc.any(pa.array([bool(pc.any(batch.column(i)).as_py()) for i in flag_indices])).as_py()
                            if flagged:
                                with (events/(run+'-anomalies.jsonl')).open('a') as log:
                                    log.write(json.dumps({'table':t,'ordinal_start':ordinal,'ordinal_end':ordinal+batch.num_rows-1,'flags':{batch.schema.names[i]:int(pc.sum(pc.cast(batch.column(i),pa.int64())).as_py()) for i in flag_indices}})+'\n')
                        ordinal+=batch.num_rows;batches+=1
                        if fail_after_batches and batches>=fail_after_batches:raise InterruptedRun('intentional_failure_injection')
                finally:writer.close();reader.close()
                expected=dig.result();expected_stats=stats.result()
                if expected['rows']!=spec['expected_rows']:raise ContractError('row_count_mismatch:'+t)
                actual,actual_stats,files=verify_parquet(stage/t,expected,expected_stats)
                c=duckdb.connect();table_key_checks(c,stage/t,spec.get('unique_key',[]));c.close()
                manifest['tables'][t]={'source_sha256':spec['sha256'],'logical_content':actual,'statistics':actual_stats,'parquet_files':files,'elapsed_seconds':time.perf_counter()-ts}
            manifest['relationships']=relationship_checks(stage)
            if 'transaction_data' in manifest['tables'] and 'exact_amount_sums' in manifest['relationships']:
                sums=manifest['tables']['transaction_data']['statistics']['exact_decimal_sums']
                for col,val in manifest['relationships']['exact_amount_sums'].items():
                    if Decimal(val)!=Decimal(sums[col]):raise ContractError('independent_decimal_sum_mismatch')
            for t,s in cfg['tables'].items():
                if sha(raw/s['file'])!=s['sha256']:raise ContractError('source_changed_during_ingestion')
            manifest['elapsed_seconds']=time.perf_counter()-start
            # ru_maxrss is bytes on macOS, KiB on Linux; process peak includes validation.
            peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            manifest['process_peak_rss_bytes']=int(peak if sys.platform=='darwin' else peak*1024)
            manifest['environment']={'python':sys.version,'pyarrow':pa.__version__,'duckdb':duckdb.__version__}
            manifest['status']='complete'
            if pointer.exists():
                _,_,previous=current_manifest(out,pointer)
                if previous['build_key']==build_key:
                    manifest['rerun_comparison']={'same_build_key':True,'logical_content_equal':all(previous['tables'][t]['logical_content']==v['logical_content'] and previous['tables'][t]['statistics']==v['statistics'] for t,v in manifest['tables'].items()),'parquet_byte_hashes_equal':all(previous['tables'][t]['parquet_files']==v['parquet_files'] for t,v in manifest['tables'].items())}
                    if not manifest['rerun_comparison']['logical_content_equal']:raise ContractError('non_deterministic_logical_rerun')
            atomic_json(stage/'run_manifest.json',manifest)
            atomic_json(stage/'COMPLETE.json',{'build_key':build_key,'manifest_sha256':sha(stage/'run_manifest.json')})
            generation=out/'generations'/run;generation.parent.mkdir(exist_ok=True);stage.rename(generation)
            atomic_json(pointer,{'release_id':release,'build_key':build_key,'generation':'generations/'+run,'manifest_sha256':sha(generation/'run_manifest.json')})
            return {'status':'published','generation':'generations/'+run,'manifest':manifest}
        except Exception as e:
            atomic_json(stage/'FAILURE.json',{'status':'failed_not_published','error_class':type(e).__name__,'table':t,'next_ordinal':ordinal,'detail':str(e),'source_unchanged':True})
            raise

def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--root',default='.');a.add_argument('--output');a.add_argument('--contracts');a.add_argument('--rebuild',action='store_true');a.add_argument('--fail-after-batches',type=int)
    args=a.parse_args();result=ingest(args.root,args.contracts,args.output,args.rebuild,args.fail_after_batches)
    print(json.dumps({k:v for k,v in result.items() if k!='manifest'},indent=2))
if __name__=='__main__':main()
