"""Compress a separate historical SNR survey into pooled 2 m ENU cells."""
import numpy as np
from pathlib import Path
import sys
def fit(swap,link,target):
 masks=np.loadtxt(swap/'raw/masks.csv',delimiter=',').sum(0)
 tables=[np.loadtxt(swap/f'raw/table{i}.csv',delimiter=',') for i in (3,1,4)]
 w=masks*np.array([a[0,3] for a in tables])
 curve=sum(weight*a[:,1] for weight,a in zip(w,tables))/w.sum()
 data=[]
 for r in range(1,7):
  pos=np.loadtxt(link/f'split/positions{r}.csv',delimiter=',')[:,:2]
  snr=np.stack([np.fromfile(swap/f'raw/s{983000+100*r+j}.bin','<f8').reshape(len(pos),9) for j in range(1,21)])
  data.append(np.column_stack([pos,np.interp(snr,tables[0][:,0],curve).mean(0)]))
 a=np.vstack(data);uni,idx=np.unique(np.floor(a[:,:2]/2),axis=0,return_inverse=True);idx=idx.ravel()
 out=np.zeros((len(uni),a.shape[1]));np.add.at(out,idx,a)
 out/=np.bincount(idx.ravel())[:,None];np.savetxt(target,out,delimiter=',',fmt='%.9g')
 print(len(out),'cells')
if __name__=='__main__':fit(*map(Path,sys.argv[1:]))
