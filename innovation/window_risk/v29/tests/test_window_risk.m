function groups=test_window_risk(e)
groups=0;c=e.cfg;z=innovation_fast_worlds(48,2,6,c.innovation.sampleSeed);
assert(isequal(z(1:24,:,:),-z(25:48,:,:)) && isequal(z,innovation_fast_worlds(48,2,6,c.innovation.sampleSeed)));groups=groups+1;
% E[bad(window payload)] must be evaluated before integrating the fades.
st=struct('time',.1,'serving',1);c.innovation.horizon=.1;g=innovation_planning_grid(st,c,e.profile,e.bank);
nt=numel(0:c.dT:c.innovation.horizon);p=ones(2,1,nt,3);p(1,:,:,:)=0;p(2,:,:,:)=1;
path=struct('segments',[0 .1 1]);[~,out]=innovation_score_path(path,g,p,c,zeros(0,2));
assert(out(1)==.1 && out(2)==0 && mean(out)==.05);groups=groups+1;
% Exact sparse accumulation must match the legacy enumeration on varied
% PHY curves and packets, including a partial initial service window.
st.time=.132037;c.innovation.horizon=.5;g=innovation_planning_grid(st,c,e.profile,e.bank);
nt=numel(0:c.dT:c.innovation.horizon);stream=RandStream('mt19937ar','Seed',820017);p=rand(stream,4,2,nt,3);
path=struct('segments',[0 .041 1;.041 .063 0;.063 .5 2]);[v,a,d]=innovation_score_path(path,g,p,c,[.2 .201]);
old=c;old.innovation.windowRiskPlanning=false;[v0,a0,d0]=innovation_score_path(path,g,p,old,[.2 .201]);
assert(max(abs(v-v0))<1e-5 && isequal(a,a0) && max(abs(d.futurePayload-d0.futurePayload),[],'all')<1e-5);groups=groups+1;
% Delivered quality estimates affect the completed prefix; resource-only
% upper bounds and the unreported part remain separately identifiable.
st=struct('time',.052037,'serving',1,'pastServingReports',[.000125 .006 1 -10 1;.020125 .026 1 -10 1]);
g=innovation_planning_grid(st,c,e.profile,e.bank);assert(g.prefixUpper(1)<g.prefixResourceUpper(1));groups=groups+1;
st.pastServingReports(1,2)=.1;failed=false;try,innovation_planning_grid(st,c,e.profile,e.bank);catch ex,failed=strcmp(ex.identifier,'lbs:FutureQualityPrefix');end
assert(failed);groups=groups+1;
st=struct('time',.015,'retentionHealthy',true);c=e.cfg;c.innovation.computeDelay=.025;
d=innovation_action_delays(st,c,.025);assert(numel(d)>1 && all(d>=.025) && all(d<=.125));
assert(any(abs(st.time+d+c.innovation.dispatchDecisionDelay+c.T_prepISAC+c.innovation.handoverInterruptionPrior/2-.1)<1e-10));groups=groups+1;
st.retentionHealthy=false;assert(isequal(innovation_action_delays(st,c,.025),.025));groups=groups+1;
end
