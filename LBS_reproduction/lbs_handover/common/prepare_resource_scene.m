function geo=prepare_resource_scene(geo,sc)
%PREPARE_RESOURCE_SCENE Current channel with last completed SS burst's beam.
% Only the selected index is delayed. No future channel/beam is used.
nG=size(sc.gNB,1);nb=geo.nb;geo.snr_cb_previousBeam=zeros(nG,nb);
geo.previousCodebookBeam=zeros(nG,nb);
geo.codebookBestBeam=zeros(nG,nb);
for g=1:nG
 h=reshape(double(geo.h_snr(:,g,:)),size(geo.h_snr,1),nb);
 power=abs(sc.codebookVecs.'*h).^2;[peak,index]=max(power,[],1);
 assert(max(abs(10*log10(max(peak,1e-10))-geo.snr_cb(g,:)))<1e-3);
 previous=[index(1),index(1:end-1)];
 chosen=power(sub2ind(size(power),previous,1:nb));
 geo.snr_cb_previousBeam(g,:)=10*log10(max(chosen,1e-10));
 geo.previousCodebookBeam(g,:)=previous;
 geo.codebookBestBeam(g,:)=index;
end
end
