function map=innovation_make_public_map(G,polygons,spacing,bounds)
% Rasterize ONLY public building geometry. No route, channel, ray or LoS log.
x=(floor(bounds(1)/spacing):ceil(bounds(2)/spacing))*spacing;
y=(floor(bounds(3)/spacing):ceil(bounds(4)/spacing))*spacing;[X,Y]=meshgrid(x,y);P=[X(:) Y(:)];
blocked=false(numel(y),numel(x),size(G,1));tol=1e-9;
for g=1:size(G,1)
 dx=P(:,1)-G(g,1);dy=P(:,2)-G(g,2);hit=false(size(dx));
 for k=1:numel(polygons)
  b=polygons{k};v=b.vertices;H=b.height;
  if inpolygon(G(g,1),G(g,2),v(:,1),v(:,2)) && G(g,3)<H,hit(:)=true;break;end
  inside=inpolygon(P(:,1),P(:,2),v(:,1),v(:,2));hit=hit|(inside & 1.5<H);
  if any(v(1,:)~=v(end,:)),v=[v;v(1,:)];end
  for j=1:size(v,1)-1
   a=v(j,:)-G(g,1:2);edge=v(j+1,:)-v(j,:);den=dx*edge(2)-dy*edge(1);
   t=(a(1)*edge(2)-a(2)*edge(1))./den;u=(a(1)*dy-a(2)*dx)./den;
   h=G(g,3)+t*(1.5-G(g,3));
   hit=hit|(abs(den)>tol & t>tol & t<1-tol & u>=-tol & u<=1+tol & h<H);
  end
 end
 blocked(:,:,g)=reshape(hit,numel(y),numel(x));
end
map=struct('x',x,'y',y,'blocked',blocked,'G',G,'spacing',spacing,'publicGeometryOnly',true);
end
