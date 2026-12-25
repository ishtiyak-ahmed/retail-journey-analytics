"""Exact implemented function extract; private-data orchestration omitted."""
import numpy as np
from scipy.special import expit

def marginal_contrast(params,cov,x,exposure_index,link='logit'):
 eta=x@params;observed=x[:,exposure_index]
 if link=='logit':
  p0=expit(eta-params[exposure_index]*observed);p1=expit(eta+params[exposure_index]*(1-observed))
  v0=p0*(1-p0);v1=p1*(1-p1)
  g0=x.T@v0/len(x);g1=x.T@v1/len(x);g0[exposure_index]=0;g1[exposure_index]=v1.mean()
 else:
  p0=eta-params[exposure_index]*observed;p1=eta+params[exposure_index]*(1-observed)
  g0=x.mean(axis=0);g1=g0.copy();g0[exposure_index]=0;g1[exposure_index]=1
 gd=g1-g0;se=float(np.sqrt(max(0,gd@cov@gd)));se0=float(np.sqrt(max(0,g0@cov@g0)));se1=float(np.sqrt(max(0,g1@cov@g1)))
 gap=float(p1.mean()-p0.mean())
 return {'shared_population_arm0_predicted_probability':float(p0.mean()),'shared_population_arm1_predicted_probability':float(p1.mean()),'arm0_ci_low':float(p0.mean()-1.96*se0),'arm0_ci_high':float(p0.mean()+1.96*se0),'arm1_ci_low':float(p1.mean()-1.96*se1),'arm1_ci_high':float(p1.mean()+1.96*se1),'gap_pp':gap*100,'ci_low_pp':100*(gap-1.96*se),'ci_high_pp':100*(gap+1.96*se),'contrast_se_pp':100*se,'prediction_min':float(min(p0.min(),p1.min())),'prediction_max':float(max(p0.max(),p1.max())),'out_of_range_prediction_fraction':float(((p0<0)|(p0>1)|(p1<0)|(p1>1)).mean())}
