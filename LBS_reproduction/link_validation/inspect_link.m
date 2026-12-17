function inspect_link
[c,sc,rt,phy,pr,b,root]=setup_lbs(); V=load_throughput_bank(root,'validation');
id=0; rows=[];
for g=1:sc.nG
 for p=1:size(rt.pts,1)
  x=rt.links(g,p);q=[rt.pts(p,:) c.hUE]-sc.gNB(g,:);d=norm(q);
  el=asin(q(3)/d);az=atan2(q(2),q(1));fs=20*log10(4*pi*d*c.fc/299792458);
  vals=nan(1,6);
  if x.nRays
   dif=abs(angle(exp(1i*(x.aod(1,:)-az))))+abs(x.aod(2,:)-el);
   [dm,j]=min(dif);
   vals=[j rad2deg(dm) x.pl_dB(j)-fs x.pl_dB(1) x.aod(:,1)'];
  end
  rows(end+1,:)=[g p x.los x.nRays d az el fs vals];
 end
end
writematrix(rows,'audit/rays.csv');writematrix(sc.gNB,'audit/gnb.csv');writematrix(rt.pts,'audit/pts.csv');
los=rows(:,3)>0;
fprintf('pairs %d los %d firstMismatch %d maxAoDerr %.4gdeg fsDeltaRange %.5g %.5g noRays %d\n',size(rows,1),sum(los),nnz(rows(los,9)~=1),max(rows(los,10)),min(rows(los,11)),max(rows(los,11)),nnz(rows(:,4)==0));
fprintf('noise %.6g dBm; array power %.6g dB\n',-174+10*log10(c.NRB*12*c.scs)+c.NF_dB,10*log10(prod(c.NgNB)*prod(c.NUE)));
fprintf('norm/peak error %.4g\n',max(abs(sum(abs(sc.codebookVecs).^2)-1)));
writematrix([phy.snr_dB(:),phy.ber(:),phy.bler(:),phy.rawBer(:)],'audit/legacy.csv');
for j=[1,3,4]
 p=b(1,j);v=V(1,j);d=[p.snr_dB(:),p.ber(:),p.bler(:),p.rawBer(:)];writematrix(d,sprintf('audit/phy%d.csv',j));
 t=[v.snr_dB(:),v.ber(:),v.bler(:),v.rawBer(:)];writematrix(t,sprintf('audit/validation%d.csv',j));
 fprintf('type %d TBS %d monotoneErr %d validation max abs BER %.5g BLER %.5g\n',j,p.tbs,nnz(diff(d(:,2))>0),max(abs(interp1(d(:,1),d(:,2),t(:,1))-t(:,2))),max(abs(interp1(d(:,1),d(:,3),t(:,1))-t(:,3))));
end
disp('AUDIT_OK');
end
