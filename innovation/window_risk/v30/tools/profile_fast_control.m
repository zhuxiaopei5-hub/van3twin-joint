function profile_fast_control()
e=innovation_setup();c=e.cfg;sc=build_scenario(c);times=[];rows=struct([]);
for k=1:36
 epochs=[5 20 35];now=epochs(mod(k-1,3)+1);
 m=innovation_motion('init');m.ready=true;m.position=[-12+mod(k,6)*4;0];m.velocity=[12*(-1)^mod(k,2);0];m.time=now;
 m.positionStd=.5;m.velocityStd=.5;m.turnRate=.1*mod(k,3);m.turnRateStd=.35;
 counts=zeros(sc.nG,1);counts(2)=mod(k,3)*8;
 st=innovation_public_state(now,1,m.position,m,counts,2,sc.gNB,sc.gNBpsi,0,false,-inf(sc.nG,1),-inf(sc.nG,1),false,c);
 b=predict_link_belief('init',sc.nG,c);b.time(1)=now-.01;b.delivery(1)=now-.005;b.position(:,1)=st.position;
 b.variance(1)=1;b.lastSNR(1)=-8+mod(k,4)*4;
 b.mean(1)=b.lastSNR(1)-innovation_nominal_snr(st.position,sc.gNB(1,:),sc.gNBpsi(1),c);
 [local,budget,fast]=innovation_planning_context(st,c);
 tt=tic;plan=plan_information_handover(st,b,local,e.profile,e.bank);elapsed=toc(tt);times(end+1)=elapsed;
 row=struct('fixture',k,'episodeTime',now,'seconds',elapsed,'budgetSeconds',budget,'fastRecovery',fast,'deadlineMet',elapsed<=budget,'kind',plan.kind);
 if isempty(rows),rows=row;else,rows(end+1)=row;end %#ok<AGROW>
end
folder=fullfile(e.root,'experiments/diagnostics');if ~exist(folder,'dir'),mkdir(folder);end
writetable(struct2table(rows),fullfile(folder,'fast_control_public_profile.csv'));
s=struct('runnerSha256',innovation_file_sha256([mfilename('fullpath') '.m']),'sourceRevision',innovation_revision(e.root),'fixtures',numel(rows),'fixedBudgetSeconds',budget, ...
 'coldMaximumSeconds',max(times),'warmMaximumSeconds',max(times(13:end)),'warmMedianSeconds',median(times(13:end)), ...
 'warmMisses',sum(times(13:end)>budget),'budgetChanged',false, ...
 'scope','Outcome-independent public fixtures. Every production call still measured and rejected on overrun. This profiling never changes runtime_budget.json.');
fid=fopen(fullfile(folder,'fast_control_public_profile.json'),'w');fprintf(fid,'%s\n',jsonencode(s,PrettyPrint=true));fclose(fid);disp(s);
end
