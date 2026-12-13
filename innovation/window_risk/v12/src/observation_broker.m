function varargout=observation_broker(cmd,varargin)
%OBSERVATION_BROKER Simulator-owned private queue; only poll output is public.
% Acquisition and delivery are distinct events. Neither request() nor public
% state contains an unobserved/future neighbour measurement. The world calls
% acquire() only at the declared acquisition timestamp.
switch cmd
 case 'init'
  n=varargin{1};cfg=varargin{2};b=struct('nG',n,'queue',struct([]),'nextId',1, ...
   'spentProbeBits',0,'lastProbe',-inf(n,1),'gaps',zeros(0,2),'reports',struct([]), ...
   'deniedBudget',0,'dropped',0,'uplinkPRBSymbols',0,'servingRequests',0,'neighbourRequests',0);
  varargout={b};
 case 'request_serving'
  [b,cell,t,cfg]=varargin{:};r=makeRequest(b.nextId,'serving',cell,cell,t,t,cfg);
  b=append(b,r);b.servingRequests=b.servingRequests+1;varargout={b,r};
 case 'request_neighbour'
  [b,source,cell,t,position,cfg,p,bank]=varargin{:};
  [a,z,cost]=innovation_probe_slot(t,cfg,p,bank);ok=true;reason='accepted';
  if ~isfinite(a),ok=false;reason='no-slot';
  elseif t-b.lastProbe(cell)<cfg.innovation.probeCooldown,ok=false;reason='cooldown';
  elseif ~isempty(b.queue) && any(strcmp({b.queue.type},'neighbour') & ~[b.queue.delivered]),ok=false;reason='pending';
  elseif cost+b.spentProbeBits>cfg.innovation.probeBudgetFraction*innovation_capacity(cfg,p,bank,t)+1e-6
   ok=false;reason='budget';b.deniedBudget=b.deniedBudget+1;
  end
  r=struct([]);
  if ok
   r=makeRequest(b.nextId,'neighbour',source,cell,a,z,cfg);r.position=position(:);
   r.reservedPayloadBits=cost;b=append(b,r);b.lastProbe(cell)=t;
   b.spentProbeBits=b.spentProbeBits+cost;b.gaps(end+1,:)=[a z];
   b.neighbourRequests=b.neighbourRequests+1;
  end
  varargout={b,ok,r,reason};
 case 'next'
  [b,t]=varargin{:};next=inf;
  for j=1:numel(b.queue)
   r=b.queue(j);if r.delivered,continue;end
   times=[r.start r.acquiredTime r.deliveryTime];times=times(times>t+1e-10);
   if ~isempty(times),next=min(next,min(times));end
  end
  varargout={next};
 case 'due_acquisition'
  [b,t]=varargin{:};r=b.queue;
  if isempty(r),varargout={r};else,varargout={r(~[r.acquired] & abs([r.acquiredTime]-t)<1e-9)};end
 case 'acquire'
  [b,id,t,snr,noise,drop,position,cfg]=varargin{:};j=find([b.queue.id]==id,1);r=b.queue(j);
  assert(~r.acquired && abs(t-r.acquiredTime)<1e-9,'lbs:AcquisitionClock','Invalid acquisition time');
  r.acquired=true;r.position=position(:);r.valid=isfinite(snr) && ~drop;
  sd=cfg.innovation.servingNoiseStd;if strcmp(r.type,'neighbour'),sd=cfg.innovation.probeNoiseStd;end
  if r.valid,r.privateValue=cfg.innovation.quantizationDB*round((snr+sd*noise)/cfg.innovation.quantizationDB);
  else,r.privateValue=NaN;end
  r.variance=sd^2+cfg.innovation.quantizationDB^2/12;b.queue(j)=r;varargout={b};
 case 'poll'
  [b,t,cfg]=varargin{:};visible=struct([]);
  for j=1:numel(b.queue)
   r=b.queue(j);if r.delivered || r.deliveryTime>t+1e-10,continue;end
   assert(r.acquired,'lbs:EarlyDelivery','Delivery preceded acquisition');
   r.delivered=true;b.queue(j)=r;b.uplinkPRBSymbols=b.uplinkPRBSymbols+cfg.innovation.reportPRBs*cfg.innovation.reportSymbols;
   msg=rmfield(r,{'privateValue','acquired','delivered'});msg.snr=r.privateValue;
   maximumAge=cfg.innovation.servingMaxAge;if strcmp(r.type,'neighbour'),maximumAge=cfg.innovation.probeMaxAge;end
   msg.expired=t-r.acquiredTime>maximumAge+1e-10;msg.valid=msg.valid && ~msg.expired;
   assert(msg.acquiredTime<=msg.deliveryTime && msg.deliveryTime<=t+1e-10);
   if isempty(visible),visible=msg;else,visible(end+1)=msg;end %#ok<AGROW>
   if isempty(b.reports),b.reports=msg;else,b.reports(end+1)=msg;end %#ok<AGROW>
   if ~r.valid,b.dropped=b.dropped+1;end
  end
  % Delivered reports live in the immutable public log. Keep only pending
  % jobs in the private queue, so a 40-second episode does not repeatedly
  % scan thousands of historical reports at every radar timestamp.
  if ~isempty(b.queue),b.queue=b.queue(~[b.queue.delivered]);end
  varargout={b,visible};
 otherwise,error('lbs:BrokerCommand','Unknown broker operation');
end
end

function r=makeRequest(id,type,source,cell,start,finish,cfg)
delay=cfg.innovation.servingDelay;if strcmp(type,'neighbour'),delay=cfg.innovation.probeDelay;end
[u,v]=innovation_next_ul(finish+delay,cfg);
r=struct('id',id,'type',type,'source',source,'cell',cell,'start',start,'acquiredTime',finish, ...
 'deliveryTime',v,'ulStart',u,'position',nan(2,1),'reservedPayloadBits',0, ...
 'acquired',false,'delivered',false,'valid',false,'privateValue',NaN,'variance',NaN);
end
function b=append(b,r)
if isempty(b.queue),b.queue=r;else,b.queue(end+1)=r;end
b.nextId=b.nextId+1;
end
