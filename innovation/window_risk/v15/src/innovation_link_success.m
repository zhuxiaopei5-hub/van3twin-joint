function success=innovation_link_success(level,fadingStd,p,bank)
% Exact Gaussian fading curves; scalar std lookup avoids full-LUT scans.
persistent modelKeys cachedStd cachedCurves
if isempty(modelKeys),modelKeys=cell(1,3);cachedStd=cell(1,3);cachedCurves=cell(1,3);end
N=size(level,1);ng=size(level,2);nt=size(level,3);success=zeros(N,ng,nt,3);grid=(-60:.25:80)';
for kind=1:3
 if kind==1,phy=bank(p.cdmGroups,3);elseif kind==2,phy=bank(p.cdmGroups,1);else,phy=bank(p.cdmGroups,4);end
 signature=[p.cdmGroups phy.tbs phy.snr_dB(:).' phy.bler(:).'];
 if ~isequal(modelKeys{kind},signature),modelKeys{kind}=signature;cachedStd{kind}=[];cachedCurves{kind}={};end
 for g=1:ng
  sd=fadingStd(g,1);found=find(cachedStd{kind}==sd,1);
  if isempty(found)
   smooth=innovation_gaussian_success(grid,sd,phy);cachedStd{kind}(end+1)=sd;cachedCurves{kind}{end+1}=smooth;
   if numel(cachedStd{kind})>512,cachedStd{kind}(1)=[];cachedCurves{kind}(1)=[];end
  else,smooth=cachedCurves{kind}{found};end
  value=reshape(level(:,g,:),N,nt);q=min(max((value-grid(1))/.25+1,1),numel(grid));
  low=min(floor(q),numel(grid)-1);fraction=q-low;
  probability=reshape(smooth(low),size(low)).*(1-fraction)+reshape(smooth(low+1),size(low)).*fraction;
  success(:,g,:,kind)=reshape(probability,N,1,nt);
 end
end
end
