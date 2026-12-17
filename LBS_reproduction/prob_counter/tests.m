function tests()
setup_lbs();
for mode={'consecutive_text','algorithm2','cumulative_algorithm'}
 md=mode{1}; isA=strcmp(md,'algorithm2');isC=strcmp(md,'consecutive_text');
 P=eye(3);f=paper_ptc('init');
 for i=[2 3 2]
  [f,y]=ptc_step(f,P(:,i),i+1,true,2,md);
 end
 assert(y==3*double(~isC));
 f=paper_ptc('init');
 [f,y]=ptc_step(f,P(:,2),0,false,2,md);assert(y==0 && f.counts(2)==isA)
 [f,y]=ptc_step(f,P(:,2),4,true,2,md);assert(y==4*isA)
 f=paper_ptc('init');
 [f,y]=ptc_step(f,P(:,1),3,true,2,md);assert(y==0)
 [f,y]=ptc_step(f,P(:,1),4,false,2,md);assert(y==0)
 [f,y]=ptc_step(f,P(:,1),4,true,2,md);assert(y==4*isA)
 f=paper_ptc('init');
 [f,y]=ptc_step(f,P(:,1),0,false,0,md);assert(y==0)
 [f,y]=ptc_step(f,P(:,1),4,true,0,md);assert(y==4)
 f=paper_ptc('init');for i=1:32,[f,y]=ptc_step(f,P(:,3),6,true,32,md);assert(y==6*(i==32));end
end
disp('PTC_TESTS_OK')
end
