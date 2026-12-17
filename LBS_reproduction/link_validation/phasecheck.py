from geometry import *
x=load('spatial')
d=x[x[:,2]==1];r=load('rays')
a=d[:,5]-d[:,3]*(2*np.pi*35e9/299792458)
z=abs(np.angle(np.exp(1j*a)))
azi=abs(np.angle(np.exp(1j*(d[:,8]-d[:,6]-np.pi))))
el=abs(d[:,9]+d[:,7])
assert max(z)<1.e-6 and max(azi)<1.e-3 and max(el)<1.e-3
print('LOS',len(d),'max phase error',max(z),'az err',max(azi),'el err',max(el))
for i in [1,3,4]:
 t=load(f'phy{i}');v=load(f'validation{i}');assert np.all(np.diff(t[:,0])>0)
 assert np.all(np.diff(t[:,1])<=0) and np.all((t[:,1:]>=0)&(t[:,1:]<=1))
 print('bank',i,'BER,BLER max difference',*[np.max(abs(np.interp(v[:,0],t[:,0],t[:,j])-v[:,j])) for j in (1,2)])
