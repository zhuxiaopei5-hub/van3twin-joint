function crosscheck
addpath('../link_validation');
[c,sc,~,~,pr,bank]=setup_lbs();
f=fopen('output/crosscheck_plan.csv');A=textscan(f,'%f%f%s%f%s%s','Delimiter',',','HeaderLines',1);fclose(f);
err=[];
for i=1:numel(A{1})
 seed=A{1}(i);prefix=sprintf('raw/s%d',seed);
 if i==1 || A{1}(i-1)~=seed
  f=fopen([prefix '.bin'],'r','ieee-le');snr=fread(f,[sc.nG Inf],'double')';fclose(f);
  f=fopen([prefix '.csv']);fgetl(f);line=strsplit(fgetl(f),',');fclose(f);delays=sscanf(line{13},'%f|');
 end
 t=sscanf(A{5}{i},'%f|')+.005;g=sscanf(A{6}{i},'%d|');
 e=t+delays(1:length(t));nb=size(snr,1);B=(0:nb)'*c.dT;
 ts=unique([B;t;e]);lo=ts(1:end-1);hi=ts(2:end);ii=floor((lo+1e-10)/.02)+1;cellid=ones(size(lo));
 for j=1:length(t)
  cellid(lo>=t(j))=0;cellid(lo>=e(j))=g(j);
 end
 z=[lo hi cellid zeros(numel(lo),5)];on=cellid>0;
 z(on,4)=snr(sub2ind(size(snr),ii(on),cellid(on)));z(:,5)=1;
 m=payload(z,c,pr,bank);err(end+1)=abs(m.throughputMbps-A{4}(i));
 assert(err(end)<1e-6);
end
fprintf('Frozen payload versus DP, n=%d, max error %.10g Mbps\n',length(err),max(err));
end
