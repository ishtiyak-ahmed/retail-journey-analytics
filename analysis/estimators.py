"""Same-population descriptive rates and fixed-support household resampling."""
import numpy as np,pandas as pd
OUTCOMES=['repeat_30','repeat_60','next_nondiscounted_repeat_60','any_nondiscounted_repeat_60']

def comparison(frame,households,category_order=None,outcomes=OUTCOMES,replicates=2000,seed=20261224,selected_categories=()):
 f=frame.copy();f['entry_day_discounted']=f.entry_day_discounted.astype(bool)
 counts=f.groupby(['category_id','entry_day_discounted']).size().unstack(fill_value=0).reindex(columns=[False,True],fill_value=0)
 if category_order is None:category_order=counts[counts.min(axis=1)>=30].index.tolist()
 else:
  assert set(category_order)<=set(counts.index)
  assert (counts.reindex(category_order).min(axis=1)>=30).all()
 categories=pd.Index(category_order);s=f[f.category_id.isin(categories)].copy()
 if not len(categories):raise ValueError('No supported categories')
 hi=pd.Index(households).get_indexer(s.household_key);assert (hi>=0).all()
 cells=categories.get_indexer(s.category_id)*2+s.entry_day_discounted.astype(int).to_numpy()
 n=np.bincount(cells,minlength=len(categories)*2).reshape(-1,2)
 assert (n>=30).all()
 ys=np.column_stack([s[y].astype(float).to_numpy() for y in outcomes])
 sums=np.column_stack([np.bincount(cells,weights=ys[:,k],minlength=len(categories)*2) for k in range(len(outcomes))]).reshape(len(categories),2,len(outcomes))
 rates=sums/n[:,:,None];weights=n.sum(axis=1)/n.sum();crude=sums.sum(axis=0)/n.sum(axis=0)[:,None];standardized=(weights[:,None,None]*rates).sum(axis=0)
 rng=np.random.default_rng(seed);boot_crude=np.empty((replicates,len(outcomes)));boot_std=np.empty_like(boot_crude)
 selected_idx=[categories.get_loc(k) for k in selected_categories];boot_cat=np.empty((replicates,len(selected_idx)));zero=0
 for b in range(replicates):
  freq=np.bincount(rng.integers(0,len(households),len(households)),minlength=len(households))[hi]
  bn=np.bincount(cells,weights=freq,minlength=len(categories)*2).reshape(-1,2)
  if (bn==0).any():zero+=1;raise ValueError('Zero-denominator household-bootstrap replicate; report instead of dropping')
  by=np.column_stack([np.bincount(cells,weights=freq*ys[:,k],minlength=len(categories)*2) for k in range(len(outcomes))]).reshape(len(categories),2,len(outcomes))
  br=by.sum(axis=0)/bn.sum(axis=0)[:,None];sr=(weights[:,None,None]*(by/bn[:,:,None])).sum(axis=0)
  boot_crude[b]=100*(br[1]-br[0]);boot_std[b]=100*(sr[1]-sr[0])
  if selected_idx:
   rr=by[:,:,outcomes.index('repeat_60')]/bn
   boot_cat[b]=100*(rr[selected_idx,1]-rr[selected_idx,0])
 results=[]
 for k,outcome in enumerate(outcomes):
  results.append({'metric':outcome,'entries':len(s),'households':s.household_key.nunique(),'categories':len(categories),'nondiscounted_entries':int(n[:,0].sum()),'discounted_entries':int(n[:,1].sum()),'nondiscounted_households':s.loc[~s.entry_day_discounted,'household_key'].nunique(),'discounted_households':s.loc[s.entry_day_discounted,'household_key'].nunique(),'crude_no_recorded_discount_rate':float(crude[0,k]),'crude_recorded_discount_rate':float(crude[1,k]),'crude_gap_pp':float(100*(crude[1,k]-crude[0,k])),'crude_ci_low_pp':float(np.quantile(boot_crude[:,k],.025)),'crude_ci_high_pp':float(np.quantile(boot_crude[:,k],.975)),'standardized_no_recorded_discount_rate':float(standardized[0,k]),'standardized_recorded_discount_rate':float(standardized[1,k]),'standardized_gap_pp':float(100*(standardized[1,k]-standardized[0,k])),'standardized_ci_low_pp':float(np.quantile(boot_std[:,k],.025)),'standardized_ci_high_pp':float(np.quantile(boot_std[:,k],.975)),'bootstrap_replicates':replicates,'seed':seed,'zero_denominator_replicates':zero,'support_weights_fixed':True})
 category_rows=[]
 if selected_idx:
  ri=outcomes.index('repeat_60')
  for j,idx in enumerate(selected_idx):
   category_rows.append({'category_id':categories[idx],'nondiscounted_entries':int(n[idx,0]),'discounted_entries':int(n[idx,1]),'no_recorded_discount_repeat_60':float(rates[idx,0,ri]),'recorded_discount_repeat_60':float(rates[idx,1,ri]),'gap_pp':float(100*(rates[idx,1,ri]-rates[idx,0,ri])),'ci95_low_pp':float(np.quantile(boot_cat[:,j],.025)),'ci95_high_pp':float(np.quantile(boot_cat[:,j],.975)),'bonferroni99_low_pp':float(np.quantile(boot_cat[:,j],.005)),'bonferroni99_high_pp':float(np.quantile(boot_cat[:,j],.995)),'selection':'top5_by_minimum_arm_count_not_gap'})
 return results,pd.DataFrame(category_rows),s
