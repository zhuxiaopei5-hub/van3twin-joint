function success=innovation_link_success(level,fadingStd,p,bank)
% Integrate independent fast fading, rather than keeping one fade for 1.5s.
persistent keys curves
if isempty(keys),keys={};curves={};end
N=size(level,1);ng=size(level,2);nt=size(level,3);success=zeros(N,ng,nt,3);grid=(-60:.25:80)';
for kind=1:3
 if kind==1,phy=bank(p.cdmGroups,3);elseif kind==2,phy=bank(p.cdmGroups,1);else,phy=bank(p.cdmGroups,4);end
 for g=1:ng
  sd=fadingStd(g,1);key=[p.cdmGroups kind phy.tbs sd phy.snr_dB(:).' phy.bler(:).'];
  found=find(cellfun(@(x)isequal(x,key),keys),1);
  if isempty(found)
   smooth=innovation_gaussian_success(grid,sd,phy);keys{end+1}=key;curves{end+1}=smooth;
   if numel(keys)>64,keys(1)=[];curves(1)=[];end
  else,smooth=curves{found};end
  value=reshape(level(:,g,:),N,nt);value=min(max(value,grid(1)),grid(end));
  success(:,g,:,kind)=reshape(interp1(grid,smooth,value,'linear'),N,1,nt);
 end
end
end
