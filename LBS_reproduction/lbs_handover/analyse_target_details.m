%ANALYSE_TARGET_DETAILS Tail cases and observable-core use from saved results.
root=fileparts(mfilename('fullpath'));out=fullfile(root,'results_target_repair','full_routes');details=struct();
for dataset={'synthetic','osm'}
 name=dataset{1};S=load(fullfile(out,name,'all_results.mat'));k=find(S.Ks==16);
 longest=zeros(6,20);active=0;observations=0;guards=0;beamGuards=0;
 oldOut2=zeros(6,20);newOut2=oldOut2;oldOut3=oldOut2;newOut3=oldOut2;
 oldThroughput=zeros(6,20);newThroughput=oldThroughput;newHandovers=oldThroughput;oldHandovers=oldThroughput;distanceHandovers=oldThroughput;pingpong=oldThroughput;
 for route=1:6,for j=1:20
  r=S.records{5,k,route,j};before=S.records{4,k,route,j};longest(route,j)=r.longestPoorOrInterruptedSeconds;
  active=active+r.originalActiveObservations;observations=observations+r.observations;guards=guards+r.domainGuardObservations;beamGuards=beamGuards+r.beamPredictionGuards;
  oldOut2(route,j)=before.berOut2;newOut2(route,j)=r.berOut2;oldOut3(route,j)=before.berOut3;newOut3(route,j)=r.berOut3;
  oldThroughput(route,j)=before.thr;newThroughput(route,j)=r.thr;newHandovers(route,j)=r.nHO;oldHandovers(route,j)=before.nHO;
  distanceHandovers(route,j)=S.records{3,k,route,j}.nHO;pingpong(route,j)=r.pingpong;
 end,end
 [worst,index]=max(longest(:));[route,j]=ind2sub(size(longest),index);r=S.records{5,k,route,j};before=S.records{4,k,route,j};dist=S.records{3,k,route,j};
 sorted=sort(longest(:));details.(name)=struct('originalStateUpdateFraction',active/observations,'domainGuardObservations',guards,'beamPredictionGuards',beamGuards, ...
  'oldOutageBER1e2Percent',100*mean(oldOut2,'all'),'newOutageBER1e2Percent',100*mean(newOut2,'all'), ...
  'oldOutageBER1e3Percent',100*mean(oldOut3,'all'),'newOutageBER1e3Percent',100*mean(newOut3,'all'), ...
  'p95LongestPoorSeconds',sorted(114),'maxLongestPoorSeconds',worst,'worstRoute',route,'worstSeed',40000+100*route+j, ...
  'worstBER',r.meanBER,'sameCaseOldBER',before.meanBER,'sameCaseDistanceBER',dist.meanBER,'worstEvents',r.events, ...
  'meanOldHandovers',mean(oldHandovers,'all'),'meanNewHandovers',mean(newHandovers,'all'),'meanDistanceHandovers',mean(distanceHandovers,'all'), ...
  'newPingpongCases',sum(pingpong>0,'all'),'newPingpongEvents',sum(pingpong,'all'), ...
  'throughputLossOverHalfMbpsCases',sum(newThroughput<oldThroughput-.5,'all'), ...
  'perRouteThroughputDifference',mean(newThroughput-oldThroughput,2));
end
fid=fopen(fullfile(out,'tail_and_tracking_details.json'),'w');fprintf(fid,'%s\n',jsonencode(details,PrettyPrint=true));fclose(fid);
disp(details);fprintf('TARGET_DETAILS_COMPLETE\n');
