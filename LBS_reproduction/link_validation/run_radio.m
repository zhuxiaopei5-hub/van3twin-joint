function res = run_radio(geo,sc,cfg,phy,algo,K,rsrpOff,record)
%SIMULATE_HANDOVER Causal observations and exact piecewise-constant airtime.
% Channels remain constant within each precomputed 20ms block. Events and
% radar observations retain their actual timestamps inside those blocks.
valid={'A3','DIST','PROB','PROB_PAPER','PROB6_GEOM','DIST_RG','PROB_CS','CRLBS'};
assert(ismember(algo,valid),'Unknown handover algorithm');
isISAC=~strcmp(algo,'A3');
isDist=ismember(algo,{'DIST','DIST_RG'});
isPaper=strcmp(algo,'PROB_PAPER');
isSix=strcmp(algo,'PROB6_GEOM');
useCS=ismember(algo,{'PROB_CS','CRLBS'});
useRG=ismember(algo,{'DIST_RG','CRLBS'});
G=sc.gNB; nG=sc.nG; nb=geo.nb; Ni=geo.Ni; dT=cfg.dT;
offsets=cfg.measOffsets;
if isfield(geo,'measOffsets'), offsets=geo.measOffsets; end
assert(numel(offsets)==Ni && offsets(1)==0 && all(diff(offsets)>0) && offsets(end)<dT, ...
    'Invalid observation timestamps');
if isISAC
    sampleTimes=reshape(offsets(:)+(0:nb-1)*dT,1,[]);
else
    sampleTimes=cfg.resource.a3MeasurementPhase+(0:nb-1)*dT;
end
assert(all(diff(sampleTimes)>0) && sampleTimes(end)<geo.T,'Invalid simulation horizon');
[~,s]=max(geo.rsrp_cb(:,1));
state='conn'; target=0; tCmd=inf; tEnd=inf;
lastHO=-inf; previousServing=0; nPP=0; nDeferred=0;
events=zeros(0,5); % [trigger, command, completion, source, target]
intPeriods=zeros(0,2);
filtered=[]; a3Since=nan(nG,1); dtc=zeros(nG,1);
acc=zeros(3,1); lastMan=0; lastTarget=0;
kf=[]; imm=[]; paper=[]; trackTime=NaN; trackCell=0;
paperBlock=[];paperBlockIndex=0;
six=[];sixBlock=[];sixBlockIndex=0;intent=[];sixEligible=false;
estPos=[]; estVel=zeros(2,1); estTime=NaN; heading=NaN;
probeTime=inf; probeCell=0; probeValue=NaN; probeMeasuredTime=NaN;
probeUntil=-inf; readySNR=nan(nG,1); readyTime=-inf(nG,1); probeLog=zeros(0,4);

rec.p=nan(3,Ni*nb); rec.upd=false(1,Ni*nb);
rec.measurementT=reshape(offsets(:)+(0:nb-1)*dT,1,[]);
rec.serv=zeros(1,nb); rec.t=(0:nb-1)*dT;
rec.snr=nan(1,nb);rec.ber=nan(1,nb);rec.los=false(1,nb);
if ~isISAC && cfg.resource.holdCodebook
    cfg.resource.measuredBeam=geo.codebookBestBeam(:,1);
    if record,rec.ssAvailable=false(1,nb);rec.codebookBeamAtBlock=zeros(nG,nb);end
end
if record
    rec.observations=nan(4,Ni*nb);rec.estimatedPosition=nan(2,Ni*nb);
    rec.counter=nan(1,Ni*nb);
    if isSix
        rec.pKinematic=nan(3,Ni*nb);rec.intentReady=false(1,Ni*nb);
        rec.entryHeading=nan(1,Ni*nb);rec.sixBlockCount=zeros(1,nb);
    end
    if isPaper
        rec.paperBlockP=nan(3,nb);rec.paperBlockX=nan(6,nb);rec.paperBlockCount=zeros(1,nb);
        rec.paperBlocks=struct('blockIndex',{},'serving',{},'count',{},'p',{},'x',{});
    end
end
% Segment columns [start,end,serving,SNR,LoS,BER,BLER,data-resource-fraction].
segments=zeros(0,8);
connectedTime=0; dataTime=0; goodputTime=0; weightedBER=0;
weightedSNR=0; losOutTime=0; berOutTime2=0; berOutTime3=0;
held=[];beamTime=-inf;logBeam=zeros(0,4);q=1;t=0;tol=1e-10; peakRate=(0.7/cfg.slot)*phy.tbs/1e6;
overhead=double(~isISAC)*cfg.ssbSweepOverhead;
while t < geo.T-tol
    % Process protocol events before an observation at the same timestamp.
    if strcmp(state,'prep') && t>=tCmd-tol
        state='int';
    end
    if strcmp(state,'int') && t>=tEnd-tol
        if isPaper
            [paper,rec]=commitPaperBlock(paperBlock,paper,rec,record,paperBlockIndex,s);
        end
        if isSix
            [six,rec]=commitSixBlock(sixBlock,six,rec,record,sixBlockIndex);
            sixBlock=[];intent=six_intent('commit',intent);six.p=cfg.imm.p0(:);
        end
        if target==previousServing && tEnd-lastHO<1.5, nPP=nPP+1; end
        held=[];beamTime=-inf;
  if cfg.xn && ~isempty(transfer)
   dxyz=transfer(1:3)-G(target,:)';held=[atan2(dxyz(2),dxyz(1));atan2(dxyz(3),norm(dxyz(1:2)))];beamTime=transfer(4);
  end
  previousServing=s;s=target;lastHO=tEnd;state='conn';
        tCmd=inf;tEnd=inf;
        a3Since(:)=NaN;dtc(:)=0;acc(:)=0;lastMan=0;lastTarget=0;heading=NaN;
        if ~isempty(imm),imm=imm_ekf('reset_prob',imm,cfg);end
        if isPaper,paper=[];paperBlock=[];paperBlockIndex=0;end
    end
    if probeTime<=t+tol
        readySNR(probeCell)=probeValue;readyTime(probeCell)=probeMeasuredTime;
        probeLog(end+1,:)=[probeMeasuredTime,probeTime,probeCell,probeValue]; %#ok<AGROW>
        probeTime=inf;
    end
    l=min(nb,floor((t+tol)/dT)+1);
    if q<=numel(sampleTimes) && abs(t-sampleTimes(q))<tol
        if isISAC
            i=mod(q-1,Ni)+1;l=floor((q-1)/Ni)+1;
        else
            i=1;l=q;
        end
        candidate=0;obsIndex=(l-1)*Ni+i;
        if ~strcmp(state,'int')
            ssAvailable=true;
            if ~isISAC && cfg.resource.holdCodebook
                windowStart=t-cfg.resource.ssDuration;
                ssAvailable=~any(intPeriods(:,1)<t-tol & intPeriods(:,2)>windowStart+tol);
                if ssAvailable,cfg.resource.measuredBeam=geo.codebookBestBeam(:,l);end
                if record,rec.ssAvailable(l)=ssAvailable;end
            end
            if isISAC
                if isDist && (i==1 || isempty(held)) && trackCell==s && ~isempty(kf)
                    prior=cfg;prior.dT=t-trackTime;
                    temp=kf_polar('predict',kf,prior);held=temp(1:2);beamTime=trackTime;
                end
                [z,R]=radar_observation(geo,l,i,G(s,:),cfg);
                elapsed=0;if ~isnan(trackTime),elapsed=t-trackTime;end
                stepCfg=cfg;stepCfg.dT=elapsed;
                oldPos=estPos;oldTime=estTime;
                if isDist
                    if isempty(kf) || trackCell~=s
                        kf=kf_polar('init',z,cfg);kf.P=R;
                        x=z;
                    else
                        out=kf_polar('step',kf,z,R,stepCfg);kf=out{1};x=out{2};
                    end
                    xyz=G(s,:)'+x(3)*[cos(x(2))*cos(x(1));cos(x(2))*sin(x(1));sin(x(2))];
                    kf.origin=G(s,:)';
                    estPos=xyz(1:2);
                    if ~isempty(oldPos) && t>oldTime+tol
                        estVel=(estPos-oldPos)/(t-oldTime);
                    else
                        estVel=-z(4)*[cos(z(2))*cos(z(1));cos(z(2))*sin(z(1))];
                    end
                    estTime=t;
                elseif isPaper
                    seedOnly=false;
                    if isempty(paper)
                        paper=paper_imm_ekf('init',z,R,cfg);
                        % First observation seeds acquisition once. Remaining
                        % observations in this partial block share that prior.
                        paperCfg=cfg;paperCfg.dT=0;
                        paperBlock=paper_imm_ekf('begin',paper,paperCfg);
                        paperBlockIndex=l;seedOnly=true;x=paper.combined;p=paper.p;
                    elseif isempty(paperBlock) || paperBlockIndex~=l
                        if ~isempty(paperBlock) && paperBlock.count>0
                            [paper,rec]=commitPaperBlock(paperBlock,paper,rec,record,paperBlockIndex,s);
                        end
                        paperCfg=cfg;paperCfg.dT=(l-paperBlockIndex)*dT;
                        paperBlock=paper_imm_ekf('begin',paper,paperCfg);paperBlockIndex=l;
                    end
                    if ~seedOnly
                        out=paper_imm_ekf('observe',paperBlock,z,R,z(4)<-cfg.tracking.recedingThreshold);
                        paperBlock=out{1};x=out{2};p=out{3};
                    end
                    if i==Ni && paperBlock.count>0
                        [paper,rec]=commitPaperBlock(paperBlock,paper,rec,record,l,s);
                        paperBlock=[];
                    end
                    estPos=G(s,1:2)'+x(3:4);estVel=x(5:6);estTime=t;
                elseif isSix
                    seedOnly=false;
                    if isempty(six)
                        six=six_geom_ekf('init',z,R,G(s,:),cfg);
                        intent=six_intent('init',t);sixCfg=cfg;sixCfg.dT=0;
                        sixBlock=six_geom_ekf('begin',six,G(s,:),sixCfg);
                        sixBlockIndex=l;seedOnly=true;x=six.combined;P6=six.covariance;pKin=six.p;
                    elseif isempty(sixBlock) || sixBlockIndex~=l
                        [six,rec]=commitSixBlock(sixBlock,six,rec,record,sixBlockIndex);
                        sixCfg=cfg;sixCfg.dT=(l-sixBlockIndex)*dT;
                        sixBlock=six_geom_ekf('begin',six,G(s,:),sixCfg);sixBlockIndex=l;
                    end
                    if ~seedOnly
                        out=six_geom_ekf('observe',sixBlock,z,R);sixBlock=out{1};
                        x=out{2};pKin=out{3};P6=out{4};
                    end
                    io=six_intent('step',intent,x,P6,t,cfg);intent=io{1};p=io{2};sixEligible=io{3};
                    if i==Ni && sixBlock.count>0
                        [six,rec]=commitSixBlock(sixBlock,six,rec,record,l);sixBlock=[];
                    end
                    estPos=x(3:4);estVel=x(5:6);estTime=t;
                    if record
                        rec.pKinematic(:,obsIndex)=pKin;rec.intentReady(obsIndex)=intent.ready;
                        rec.entryHeading(obsIndex)=intent.entryHeading;
                    end
                else
                    if isempty(imm)
                        xyz=G(s,:)'+z(3)*[cos(z(2))*cos(z(1));cos(z(2))*sin(z(1));sin(z(2))];
                        velocity=-z(4)*[cos(z(2))*cos(z(1));cos(z(2))*sin(z(1))];
                        X0=[xyz(1:2);velocity];
                        imm=imm_ekf('init',X0,diag([2,2,repmat(cfg.tracking.initialVelocityStd^2,1,2)]),cfg);
                        x=X0;p=imm.p;
                    else
                        if useCS
                            speed=norm(imm.x(3:4,:)*imm.p);
                            stepCfg.tracking.accelStd=cfg.tracking.accelStd*max(1,(speed/12)^2);
                        end
                        out=imm_ekf('step',imm,z,R,G(s,:),stepCfg,z(4)<-cfg.tracking.recedingThreshold);
                        imm=out{1};x=out{2};p=out{3};
                    end
                    estPos=x(1:2);estVel=x(3:4);estTime=t;
                end
                trackTime=t;trackCell=s;
                if record
                    rec.observations(:,obsIndex)=z;rec.estimatedPosition(:,obsIndex)=estPos;
                end
                allowed=strcmp(state,'conn') && t-lastHO>=cfg.handover.minInterval;
                threshold=max(K,1);
                if isDist && allowed
                    xyz=[estPos;cfg.hUE];
                    distances=sqrt(sum((G-xyz').^2,2));
                    if cfg.use3d
                        % Eq. 7/8: include the KF elevation estimate in all distances.
                        xyz=[estPos;G(s,3)+x(3)*sin(x(2))];
                        distances=sqrt(sum((G-xyz').^2,2));
                        assert(abs(distances(s)-abs(x(3)))<1e-7);
                    end
                    condition=distances+cfg.dOffset<distances(s);condition(s)=false;
                    dtc(condition)=dtc(condition)+1;dtc(~condition)=0;
                    possible=find(dtc>=threshold);
                    for c=possible'
                        if strcmp(algo,'DIST_RG')
                            future=xyz+[estVel;0]*0.9;
                            if norm(G(c,:)'-future)+cfg.dOffset>=norm(G(s,:)'-future)
                                nDeferred=nDeferred+1;continue;
                            end
                        end
                        candidate=c;break;
                    end
                    if record,rec.counter(obsIndex)=max(dtc);end
                elseif ~isDist
                    update=z(4)<-cfg.tracking.recedingThreshold;
                    if isSix,update=update && sixEligible;end
                    rec.p(:,obsIndex)=p;rec.upd(obsIndex)=update;
                    if isSix
                        heading=intent.entryHeading;
                    elseif norm(estVel)>=cfg.tracking.minHeadingSpeed
                        h=atan2(estVel(2),estVel(1));
                        if isnan(heading),heading=h;
                        elseif useCS && p(1)>0.78
                            dh=atan2(sin(h-heading),cos(h-heading));heading=heading+0.35*dh;
                        end
                    end
                    if allowed && update && ~isnan(heading)
                        [pMax,man]=max(p);
                        c=pickAlignedTarget(G,s,estPos,heading,man,cfg.blockLen);
                        if c~=lastTarget || man~=lastMan
                            acc(:)=0;lastTarget=c;lastMan=man;
                        end
                        if c>0
                            xyz=[estPos;cfg.hUE];
                            condition=man>1 || norm(G(c,:)'-xyz)+cfg.dOffset<norm(G(s,:)'-xyz);
                            if condition
                                weight=1;
                                if useCS
                                    ordered=sort(p,'descend');
                                    confidence=min(max((pMax-ordered(2))/0.65,0),1.45);
                                    weight=min(max(norm(estVel)/12,0.75),2.8)*confidence;
                                end
                                acc(man)=acc(man)+weight;
                                if acc(man)>=threshold,candidate=c;end
                            else
                                acc(:)=0;
                            end
                        else
                            acc(:)=0;
                        end
                    else
                        acc(:)=0;lastTarget=0;lastMan=0;
                    end
                    if record,rec.counter(obsIndex)=max(acc);end
                end
            elseif strcmp(state,'conn') && ssAvailable
                filtered=filter_ss(filtered,geo.rsrp_cb(:,l)+geo.rsrpNoise(:,l),cfg.alpha);
                power=filtered;
                condition=power>power(s)+rsrpOff;condition(s)=false;
                a3Since(~condition)=NaN;
                first=condition & isnan(a3Since);a3Since(first)=t;
                possible=find(condition & t-a3Since>=K*dT-tol);
                if ~isempty(possible)
                    [~,j]=max(power(possible));candidate=possible(j);
                end
            end
            if candidate>0 && useRG
                currentSNR=servingSNR(geo,l,sc,s,cfg,isISAC,estPos,estVel,estTime,t,kf,imm);
                fresh=t-readyTime(candidate)<=cfg.probe.maxAge+tol;
                if ~fresh
                    if isinf(probeTime)
                        probeCell=candidate;probeMeasuredTime=t;
                        probeValue=probeObservation(geo,l,sc,cfg,candidate,estPos);
                        probeTime=t+cfg.probe.delay;probeUntil=t+cfg.probe.duration;
                    end
                    candidate=0;nDeferred=nDeferred+1;
                else
                    snr=readySNR(candidate);
                    if currentSNR<10.5
                        ready=snr>currentSNR+1 || snr>=10;
                    else
                        ready=snr>=11.5 && snr>=currentSNR-6;
                    end
                    if ~ready,candidate=0;nDeferred=nDeferred+1;end
                end
            end
            if candidate>0
                transfer=[];
                if isDist,transfer=[estPos;G(s,3)+kf.x(3)*sin(kf.x(2));t];end
                k=size(events,1)+1;
                if isISAC,prep=cfg.T_prepISAC;times=geo.TintIsac;
                else,prep=cfg.T_prepComm;times=geo.TintComm;end
                duration=times(k); % one draw per trigger, bounds checked by indexing
                assert(prep>=0 && duration>=0,'Negative handover duration');
                target=candidate;tCmd=t+prep;tEnd=tCmd+duration;state='prep';
                events(end+1,:)=[t,tCmd,tEnd,s,target]; %#ok<AGROW>
                if tCmd<geo.T,intPeriods(end+1,:)=[tCmd,min(tEnd,geo.T)];end %#ok<AGROW>
            end
        end
        if i==1
            rec.serv(l)=s*double(~strcmp(state,'int'));
        end
        q=q+1;
        if probeTime<=t+tol
            readySNR(probeCell)=probeValue;readyTime(probeCell)=probeMeasuredTime;
            probeLog(end+1,:)=[probeMeasuredTime,probeTime,probeCell,probeValue]; %#ok<AGROW>
            probeTime=inf;
        end
        % Handle zero-preparation events before accumulating this interval.
        if strcmp(state,'prep') && tCmd<=t+tol,state='int';end
        if strcmp(state,'int') && tEnd<=t+tol,continue;end
    end
    nextSample=inf;if q<=numel(sampleTimes),nextSample=sampleTimes(q);end
    nextEvent=inf;
    if strcmp(state,'prep'),nextEvent=tCmd;
    elseif strcmp(state,'int'),nextEvent=tEnd;end
    nextProbeEnd=inf;if probeUntil>t+tol,nextProbeEnd=probeUntil;end
    nextBlock=(floor((t+tol)/dT)+1)*dT;
    nextT=min([nextSample,nextEvent,probeTime,nextProbeEnd,nextBlock,geo.T]);
    assert(nextT>t+tol/10,'Simulation clock stalled');
    dt=nextT-t;l=min(nb,floor((t+tol)/dT)+1);
    if strcmp(state,'int')
        snr=NaN;los=false;ber=NaN;bler=NaN;resource=0;serving=0;
    else
        snr=servingSNR(geo,l,sc,s,cfg,isISAC,estPos,estVel,estTime,t,kf,imm);
        los=geo.los(s,l);ber=phyValue(phy.snr_dB,phy.ber,snr);bler=phyValue(phy.snr_dB,phy.bler,snr);
        resource=double(t>=probeUntil-tol);serving=s;
        connectedTime=connectedTime+dt;dataTime=dataTime+dt*resource;
        goodputTime=goodputTime+dt*resource*(1-bler);
        weightedBER=weightedBER+dt*ber;weightedSNR=weightedSNR+dt*snr;
        losOutTime=losOutTime+dt*double(~los);
        berOutTime2=berOutTime2+dt*double(ber>1e-2);
        berOutTime3=berOutTime3+dt*double(ber>1e-3);
    end
    if serving==0 || (isISAC && isempty(held))
        logBeam(end+1,:)=[NaN NaN NaN 0];
    elseif isISAC
        assert(beamTime<t);logBeam(end+1,:)=[held(:)' beamTime s];
    else
        vec=sc.codebookAngles(:,cfg.resource.measuredBeam(s));logBeam(end+1,:)=[vec(1)+sc.gNBpsi(s) vec(2) NaN s];
    end
    if record,segments(end+1,:)=[t,nextT,serving,snr,los,ber,bler,resource];end %#ok<AGROW>
    if abs(t-(l-1)*dT)<tol
        rec.snr(l)=snr;rec.ber(l)=ber;rec.los(l)=los;rec.serv(l)=serving;
        if record && ~isISAC && cfg.resource.holdCodebook,rec.codebookBeamAtBlock(:,l)=cfg.resource.measuredBeam;end
    end
    t=nextT;
end
if isPaper
    [paper,rec]=commitPaperBlock(paperBlock,paper,rec,record,paperBlockIndex,s);
end
if isSix,[six,rec]=commitSixBlock(sixBlock,six,rec,record,sixBlockIndex);end
Tint=sum(intPeriods(:,2)-intPeriods(:,1));
assert(abs(connectedTime+Tint-geo.T)<1e-7,'Airtime accounting mismatch');
completed=events(:,3)<=geo.T+tol;
nHO=sum(completed);
completedDurations=events(completed,3)-events(completed,2);
res.nHO=nHO;res.nTriggered=size(events,1);res.T=geo.T;res.rate=nHO/geo.T;
res.pingpong=nPP;res.nDeferred=nDeferred;res.Tint=Tint;res.intPct=100*Tint/geo.T;
res.meanTint=mean(completedDurations);res.connectedTime=connectedTime;
res.dataTime=dataTime;res.probeTime=connectedTime-dataTime;
res.losOut=losOutTime/max(connectedTime,eps);
res.berOut2=berOutTime2/max(connectedTime,eps);res.berOut3=berOutTime3/max(connectedTime,eps);
res.meanBER=weightedBER/max(connectedTime,eps);res.meanSNR=weightedSNR/max(connectedTime,eps);
res.thr=peakRate*(1-overhead)*goodputTime/geo.T;
res.events=events;res.interruptionIntervals=intPeriods;res.probeEvents=probeLog;
res.model='Cartesian coordinated-turn adaptation';
if isPaper,res.model='Printed six-state paper equations; common-prior block update, restricted geometry';end
if isSix,res.model='Six-state geometric extension with separate causal intent probability';end
if record
    done=events(:,3)<=geo.T+tol;rec.beams=logBeam;rec.hoT=events(done,3)';rec.hoPair=events(done,4:5);
    rec.segments=segments;res.rec=rec;
end
end

function [filter,rec]=commitSixBlock(block,filter,rec,record,index)
if isempty(block) || block.count==0,return;end
o=six_geom_ekf('finish',block);filter=o{1};
if record,rec.sixBlockCount(index)=rec.sixBlockCount(index)+block.count;end
end

function [filter,rec]=commitPaperBlock(block,filter,rec,record,index,serving)
if isempty(block) || block.count==0,return;end
finished=paper_imm_ekf('finish',block);filter=finished{1};
if record
    rec.paperBlockP(:,index)=finished{3};rec.paperBlockX(:,index)=finished{2};
    rec.paperBlockCount(index)=finished{4}.count;
    entry=struct('blockIndex',index,'serving',serving,'count',finished{4}.count, ...
        'p',finished{3},'x',finished{2});
    rec.paperBlocks(end+1)=entry;
end
end

function snr=servingSNR(geo,l,sc,s,cfg,isISAC,pos,velocity,estimateTime,t,kf,imm)
if ~isISAC
    if cfg.resource.holdCodebook
        h=double(geo.h_snr(:,s,l));beam=sc.codebookVecs(:,cfg.resource.measuredBeam(s));
        snr=10*log10(max(abs(h.'*beam)^2,1e-10));
    else,snr=geo.snr_cb(s,l);end
    return;
end
if isempty(pos),snr=geo.snr_cb(s,l);return;end % acquisition uses the measured codebook
elapsed=max(0,t-estimateTime);pred=pos+velocity*elapsed;
if ~isempty(imm)
    step=cfg;step.dT=elapsed;x=imm_ekf('predict',imm,step);pred=x(1:2);
elseif ~isempty(kf)
    step=cfg;step.dT=elapsed;polar=kf_polar('predict',kf,step);
    xyz=kf.origin+polar(3)*[cos(polar(2))*cos(polar(1));cos(polar(2))*sin(polar(1));sin(polar(2))];
    pred=xyz(1:2);
end
rel=[pred;cfg.hUE]-sc.gNB(s,:)';
az=atan2(rel(2),rel(1))-sc.gNBpsi(s);el=atan2(rel(3),norm(rel(1:2)));
f=upa_steering(atan2(sin(az),cos(az)),el,cfg.NgNB);
h=double(geo.h_snr(:,s,l));snr=10*log10(max(abs(h.'*f)^2,1e-10));
end

function value=probeObservation(geo,l,sc,cfg,c,pos)
% Physical observation generator. Its result is only delivered after delay.
rel=[pos;cfg.hUE]-sc.gNB(c,:)';
az=atan2(rel(2),rel(1))-sc.gNBpsi(c);el=atan2(rel(3),norm(rel(1:2)));
f=upa_steering(atan2(sin(az),cos(az)),el,cfg.NgNB);
h=double(geo.h_snr(:,c,l));
noise=cfg.probe.noiseStd*geo.rsrpNoise(c,l)/1.2;
value=10*log10(max(abs(h.'*f)^2,1e-10))+noise;
end

function value=phyValue(grid,values,snr)
value=interp1(grid,values,min(max(snr,grid(1)),grid(end)),'linear');
end

function c=pickAlignedTarget(G,s,pos,heading,man,B)
angle=heading+[0,pi/2,-pi/2];direction=[cos(angle(man));sin(angle(man))];
c=0;best=inf;
for k=1:size(G,1)
    if k==s,continue;end
    delta=G(k,1:2)'-pos;longitudinal=delta'*direction;
    lateral=abs(delta(1)*direction(2)-delta(2)*direction(1));
    if longitudinal<15 || longitudinal>1.4*B || lateral>0.45*B,continue;end
    score=lateral^2+0.25*(longitudinal-0.55*B)^2;
    if score<best,best=score;c=k;end
end
end
