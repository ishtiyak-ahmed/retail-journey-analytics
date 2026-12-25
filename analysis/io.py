from pathlib import Path
import json,hashlib,time,resource,sys
import numpy as np
PRIVATE=Path('.private/phase_d');EVIDENCE=Path('docs/phase_d_evidence');AGG=Path('docs/phase_d_aggregates')
for p in [PRIVATE,EVIDENCE,AGG]:p.mkdir(parents=True,exist_ok=True)
def save(path,obj):
 def default(v):
  if isinstance(v,np.generic):return v.item()
  return str(v)
 Path(path).write_text(json.dumps(obj,indent=2,default=default,allow_nan=False))
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def export(frame,name,household_columns=(),minimum=30):
 forbidden={'household_key','basket_id','product_id','source_record_ordinal','study_day','first_observed_day','household_last_day'}
 assert not set(c.lower() for c in frame.columns)&forbidden,'Private record fields cannot be exported'
 for col in household_columns:
  if (frame[col]<minimum).any():raise ValueError('Unsuppressed small household cell:'+col)
 frame.to_csv(AGG/name,index=False)
def performance(name,start,extra=None):
 peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 p=EVIDENCE/'local_performance.json';rows=json.loads(p.read_text()) if p.exists() else []
 rows.append({'step':name,'seconds':time.perf_counter()-start,'peak_process_rss_bytes':int(peak if sys.platform=='darwin' else peak*1024),'execution':'local',**(extra or {})});save(p,rows)
