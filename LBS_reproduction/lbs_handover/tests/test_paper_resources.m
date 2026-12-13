%TEST_PAPER_RESOURCES Closed time/bit ledgers and whole-block delivery.
root=fileparts(fileparts(mfilename('fullpath')));addpath(root,fullfile(root,'common'));
testResourceLedger();

function testResourceLedger()
c=paper_resource_config();p.tbs=1000;s=paper_resource_schedule(c);
assert(isequal([s.dataSlotsPerPeriod],[28 56 112]) && s(1).drxOnSlotsPerPeriod==80);
assert(s(1).dataSlotsPerPeriod+s(1).ssReservedDownlinkSlots+s(1).offDownlinkSlots+s(1).uplinkSlotsPerPeriod+s(1).specialSlotsPerPeriod==160);
fprintf('PASS DRX, SS-window, PDSCH and TDD slot partition\n');

seg=[0 .020 1 20 1 0 0 1];r=account_paper_resources(seg,c,p);
assert(isequal([r.transmittedSlots],[28 56 112]) && isequal([r.deliveredBits],[28000 56000 112000]));
assert(abs(r(1).throughputMbps-1.4)<1e-12 && r(1).dmrsAlreadyInTBS && r(1).ssbAlreadyReserved);
fprintf('PASS exact ideal-channel capacity without double-charging DMRS or SSB\n');

seg=[0 .005 1 20 1 0 0 1;.005 .010 0 NaN 0 NaN NaN 0;.010 .020 1 20 1 0 0 1];
r=account_paper_resources(seg,c,p);assert(r(1).deliveredBits==28000 && r(1).lostDataSlots==0);
fprintf('PASS interruption solely in DRX-Off has no PDSCH payload loss\n');

seg=[0 .0000625 1 20 1 0 0 1;.0000625 .000100 0 NaN 0 NaN NaN 0;.000100 .020 2 20 1 0 0 1];
r=account_paper_resources(seg,c,p);assert(r(1).transmittedSlots==27 && r(1).interruptionLostBits==1000 && r(1).partialSlotDiscardedDataSeconds>0);
fprintf('PASS mid-slot interruption discards the complete affected transport block\n');

seg=[0 .0000625 1 20 1 0 0 1;.0000625 .020 2 20 1 0 0 1];
r=account_paper_resources(seg,c,p);assert(r(1).transmittedSlots==27);
fprintf('PASS an instantaneous cell change cannot splice one transport block\n');

base=[0 .020 1 20 1 .01 .2 1];split=repmat(base,3,1);split(:,1)=[0;.000043;.013121];split(:,2)=[.000043;.013121;.020];
a=account_paper_resources(base,c,p);b=account_paper_resources(split,c,p);
assert(max(abs([a.deliveredBits]-[b.deliveredBits]))<1e-7 && max(abs([a.BER]-[b.BER]))<1e-12);
fprintf('PASS arbitrary trace segmentation leaves delivered bits and BER invariant\n');

seg=[0 .005 1 20 1 0 0 1;.005 .020 1 -10 0 .5 1 1];
r=account_paper_resources(seg,c,p);assert(r(1).BER==0 && r(1).BLER==0 && r(1).outageLoSPercent==0);
fprintf('PASS errors outside configured PDSCH slots do not enter data BER\n');

seg=[0 .020 0 NaN 0 NaN NaN 0];r=account_paper_resources(seg,c,p);
assert(r(1).deliveredBits==0 && r(1).interruptionLostBits==28000 && isnan(r(1).BER));
fprintf('PASS all-interrupted capture closes the bit ledger without fabricated BER\n');

seg=[0 .000190 1 20 1 0 0 1];r=account_paper_resources(seg,c,p);assert(r(1).totalSlots==1 && r(1).deliveredBits==1000);
fprintf('PASS a capture ending within a slot does not deliver a partial block\n');

c=paper_resource_config('aligned');assert(~c.ablation.motionGuard && ~c.ablation.distanceRecovery && ~c.ablation.turnCommit);
c=paper_resource_config('motion');assert(c.ablation.motionGuard && ~c.ablation.distanceRecovery && ~c.ablation.turnCommit);
c=paper_resource_config('recovery');assert(c.ablation.motionGuard && c.ablation.distanceRecovery && ~c.ablation.turnCommit);
c=paper_resource_config('full');assert(c.ablation.motionGuard && c.ablation.distanceRecovery && c.ablation.turnCommit);
fprintf('PASS incremental ablation flags isolate the intended components\n');

sc.gNB=zeros(1,3);sc.codebookVecs=eye(2);g.nb=3;g.h_snr=reshape([2;1;1;3;4;1],2,1,3);
g.snr_cb=10*log10([4 9 16]);a=prepare_resource_scene(g,sc);
assert(a.previousCodebookBeam(1,2)==1 && a.snr_cb_previousBeam(1,2)==0);
g.h_snr(:,:,3)=[1;8];g.snr_cb(3)=10*log10(64);b=prepare_resource_scene(g,sc);
assert(isequal(a.snr_cb_previousBeam(:,1:2),b.snr_cb_previousBeam(:,1:2)));
fprintf('PASS codebook beam uses only the previous completed SS burst\n');

stream=RandStream('mt19937ar','Seed',98501);c=paper_resource_config();
for trial=1:20
 edges=[0;sort(rand(stream,8,1))*.020;.020];n=numel(edges)-1;
 cells=randi(stream,3,n,1)-1;ber=rand(stream,n,1)*.05;bler=rand(stream,n,1)*.5;
 seg=[edges(1:end-1),edges(2:end),cells,20*ones(n,1),ones(n,1),ber,bler,ones(n,1)];
 seg(cells==0,4)=NaN;seg(cells==0,6:7)=NaN;
 actual=account_paper_resources(seg,c,p);expected=zeros(1,3);
 for k=0:159
  start=k*c.slot;finish=(k+1)*c.slot;
  overlap=max(0,min(finish,seg(:,2))-max(start,seg(:,1)));ix=overlap>1e-12;
  if any(cells(ix)==0) || numel(unique(cells(ix)))~=1,continue;end
  success=1-sum(overlap(ix).*bler(ix))/c.slot;
  dl=mod(k,10)<7;on=mod(k,80)<40;data=k<40;
  expected=expected+p.tbs*success*[dl && data,dl && on,dl];
 end
 assert(max(abs(expected-[actual.deliveredBits]))<1e-5);
end
fprintf('PASS independent slot-by-slot reference agrees for random mid-slot handovers\n');
fprintf('ALL_PAPER_RESOURCE_TESTS_PASSED\n');
end
