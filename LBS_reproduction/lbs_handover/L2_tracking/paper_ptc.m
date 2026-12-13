function out=paper_ptc(cmd,varargin)
%PAPER_PTC Explicit text-consecutive versus literal Algorithm-2 counters.
switch cmd
 case 'init'
  out=struct('counts',zeros(3,1),'targets',zeros(3,1),'lastModel',0);
 case 'step'
  [f,p,candidate,condition,K,convention]=varargin{:};[~,m]=max(p);trigger=0;
  assert(ismember(convention,{'consecutive_text','cumulative_algorithm'}),'Invalid PTC convention');
  if strcmp(convention,'consecutive_text')
   if m~=f.lastModel,f.counts(:)=0;end
   if ~condition || candidate==0,f.counts(:)=0;end
  end
  if candidate>0 && condition
   if f.targets(m)~=candidate,f.counts(m)=0;f.targets(m)=candidate;end
   f.counts(m)=f.counts(m)+1;
   if f.counts(m)>=max(1,K),trigger=candidate;end
  end
  f.lastModel=m;out={f,trigger};
 otherwise,error('lbs:PaperPTCCommand','Unknown PTC command');
end
end
