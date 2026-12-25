"""Exact implemented function extract; private-data orchestration omitted."""
import numpy as np

def prior_features(frame,days,basket_days):
 result=frame.copy();result['prior_90_active_days']=0;result['prior_90_baskets']=0
 for h,g in result.groupby('household_key',sort=False):
  entry=g.study_day.to_numpy();d=days[h];b=basket_days[h]
  result.loc[g.index,'prior_90_active_days']=np.searchsorted(d,entry)-np.searchsorted(d,entry-90)
  result.loc[g.index,'prior_90_baskets']=np.searchsorted(b,entry)-np.searchsorted(b,entry-90)
 assert (result.prior_90_baskets>=result.prior_90_active_days).all()
 result['prior_90_extra_baskets']=result.prior_90_baskets-result.prior_90_active_days
 result['discounted_line_share']=result.discounted_line_count/result.category_line_count
 return result
