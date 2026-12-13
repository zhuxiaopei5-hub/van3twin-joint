function [loss,variance]=innovation_map_loss(positions,spread,G,cfg)
% Position-uncertain blockage mixture from an offline public geometry grid.
T=size(positions,2);ng=size(G,1);loss=zeros(ng,T);variance=loss;
if ~cfg.innovation.mapPrior || ~isfield(cfg.innovation,'publicMaps'),return;end
maps=cfg.innovation.publicMaps;map=[];
for k=1:numel(maps)
 if isequal(size(maps{k}.G),size(G)) && max(abs(maps{k}.G-G),[],'all')<1e-8,map=maps{k};break;end
end
if isempty(map),return;end
assert(map.publicGeometryOnly && ~any(isfield(map,{'geo','channels','links','los','future'})),'lbs:PrivateMap','Non-public radio data in map');
spread=reshape(spread,1,[]);if isscalar(spread),spread=repmat(spread,1,T);end
sd=hypot(spread,map.spacing/sqrt(12));a=sqrt(3)*sd;
Q=[positions positions+[a;zeros(1,T)] positions-[a;zeros(1,T)] positions+[zeros(1,T);a] positions-[zeros(1,T);a]];
x=(Q(1,:)-map.x(1))/map.spacing+1;y=(Q(2,:)-map.y(1))/map.spacing+1;
inside=x>=1 & x<=numel(map.x) & y>=1 & y<=numel(map.y);
x=min(max(x,1),numel(map.x)-1e-10);y=min(max(y,1),numel(map.y)-1e-10);ix=floor(x);iy=floor(y);fx=x-ix;fy=y-iy;
ny=numel(map.y);nx=numel(map.x);base=iy+(ix-1)*ny+(0:ng-1)'*(ny*nx);B=double(map.blocked);
v=B(base).*(1-fx).*(1-fy)+B(base+ny).*fx.*(1-fy)+B(base+1).*(1-fx).*fy+B(base+ny+1).*fx.*fy;v(:,~inside)=.5;
v=reshape(v,ng,T,5);prob=v(:,:,1)/3+sum(v(:,:,2:5),3)/6;
delta=[positions;repmat(cfg.hUE,1,T)];distance=max(4,sqrt((G(:,1)-delta(1,:)).^2+(G(:,2)-delta(2,:)).^2+(G(:,3)-delta(3,:)).^2));
f=cfg.fc/1e9;los=32.4+21*log10(distance)+20*log10(f);nlos=max(los,22.4+35.3*log10(distance)+21.3*log10(f)-.3*(cfg.hUE-1.5));
extra=nlos-los;loss=prob.*extra;variance=prob.*(1-prob).*extra.^2;
end
