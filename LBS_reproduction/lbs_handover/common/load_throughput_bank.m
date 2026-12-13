function bank=load_throughput_bank(root,phase)
if nargin<2,phase='calibration';end
bank=struct([]);cfg=throughput_audit_config();
for g=[1 2]
 for j=1:4
  ns=[6 10 14 14];suffix='';if j==4,suffix='_ssb';end
  C=load(fullfile(root,'results_throughput_alignment','phy',phase,sprintf('cdm%d_symbols%d%s.mat',g,ns(j),suffix)));
  assert_throughput_phy_config(C.cfg,cfg);[~,~,phy]=throughput_pdsch(cfg,g,ns(j),j==4);
  assert(C.result.phy.tbs==phy.tbs && C.result.phy.G==phy.G);
  for field={'snr_dB','ber','bler','rawBer'},phy.(field{1})=C.result.phy.(field{1});end
  if isempty(bank),bank=repmat(phy,2,4);else,bank(g,j)=phy;end
 end
end
end
