import unittest,json,tempfile
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit
from analysis.estimators import comparison
from analysis.adjustment import marginal_contrast
from analysis.prepare import prior_features
from analysis.io import export

class StatisticsTests(unittest.TestCase):
 def fixture(self):
  rows=[]
  for cat in ['a','b']:
   for i in range(100):
    rows.append(dict(category_id=cat,household_key=str(i),entry_day_discounted=i>=50,repeat_60=int(i%5==0)))
  return pd.DataFrame(rows)
 def test_denominator_and_seed(self):
  f=self.fixture();a,_,s=comparison(f,[str(i) for i in range(100)],outcomes=['repeat_60'],replicates=100)
  b,_,_=comparison(f,[str(i) for i in range(100)],outcomes=['repeat_60'],replicates=100)
  self.assertEqual(a,b);self.assertEqual(a[0]['entries'],200);self.assertEqual(a[0]['households'],100)
  self.assertAlmostEqual(a[0]['standardized_no_recorded_discount_rate'],.2)
 def test_unsupported_category_excluded(self):
  f=self.fixture();small=f.head(10).copy();small['category_id']='small'
  a,_,s=comparison(pd.concat([f,small]),[str(i) for i in range(100)],outcomes=['repeat_60'],replicates=20)
  self.assertEqual(a[0]['categories'],2);self.assertEqual(len(s),200)
 def test_zero_cluster_denominator_fails(self):
  f=self.fixture();f['household_key']=np.where(f.entry_day_discounted,'1','0')
  with self.assertRaisesRegex(ValueError,'Zero-denominator'):comparison(f,['0','1'],outcomes=['repeat_60'],replicates=100)
 def test_temporal_boundaries(self):
  f=pd.DataFrame(dict(household_key=['x'],study_day=[100],discounted_line_count=[1],category_line_count=[2]))
  r=prior_features(f,{'x':np.array([9,10,99,100,101])},{'x':np.array([9,10,99,99,100,101])})
  self.assertEqual(r.prior_90_active_days.iloc[0],2);self.assertEqual(r.prior_90_extra_baskets.iloc[0],1)
 def test_marginal_delta_gradient(self):
  x=np.array([[1,0,-1],[1,1,0],[1,0,2],[1,1,1]],float);p=np.array([-.5,.3,.2]);cov=np.eye(3)*.02
  def gap(beta):
   z=x.copy();z[:,1]=1;w=x.copy();w[:,1]=0
   return expit(z@beta).mean()-expit(w@beta).mean()
  grad=np.array([(gap(p+np.eye(3)[j]*1e-6)-gap(p-np.eye(3)[j]*1e-6))/2e-6 for j in range(3)])
  r=marginal_contrast(p,cov,x,1)
  self.assertAlmostEqual(r['gap_pp'],gap(p)*100);self.assertAlmostEqual(r['contrast_se_pp'],np.sqrt(grad@cov@grad)*100,places=7)
 def test_export_privacy(self):
  with self.assertRaises(AssertionError):export(pd.DataFrame({'household_key':['secret']}),'never.csv')
  with self.assertRaises(ValueError):export(pd.DataFrame({'households':[29]}),'never.csv',household_columns=['households'])
if __name__=='__main__':unittest.main()
