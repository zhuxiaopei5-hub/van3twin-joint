function h=coherent(h,sc,c)
h.h_snr=h.cohH;h.rx=h.coh;
B=c.NRB*12*c.scs; noise=-174+10*log10(B)+c.NF_dB;
for g=1:sc.nG
 H=double(reshape(h.h_snr(:,g,:),16,[]));h.snr_cb(g,:)=10*log10(max(max(abs(sc.codebookVecs.'*H).^2,[],1),1e-10));
end
h.rsrp_cb=h.snr_cb+noise;h=prepare_resource_scene(h,sc);
end
