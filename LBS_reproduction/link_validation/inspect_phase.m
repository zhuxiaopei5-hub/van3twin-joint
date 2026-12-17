function inspect_phase
[c,sc,rt]=setup_lbs();z=[];
for g=1:9
 for p=1:size(rt.pts,1)
  k=rt.links(g,p);if ~k.los,continue;end
  d=299792458/(4*pi*c.fc)*10^(k.pl_dB(1)/20);
  for a=1:min(8,k.nRays)
   z(end+1,:)=[g p a d k.pl_dB(a) k.ph(a) k.aod(:,a)' k.aoa(:,a)'];
  end
 end
end
writematrix(z,'audit/spatial.csv');
end
