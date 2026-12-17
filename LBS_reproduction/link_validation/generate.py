from pathlib import Path
D=Path(__file__).resolve().parent;P=D.parent/'prob_counter';L=D.parent/'lbs_handover'
def sub(s,a,b):
 assert s.count(a)==1,a
 return s.replace(a,b)
# Export multipath coefficients only. The decision policies do not receive them.
s=(L/'L2_tracking/precompute_route_osm.m').read_text().replace('precompute_route_osm(', 'make_scene(')
s=sub(s,'for g = 1:nG\n    gv','''geo.cacheIndex=pIdx;
geo.rx=complex(zeros(8,nG,nb));geo.txaz=zeros(8,nG,nb);geo.txel=geo.txaz;geo.raz=geo.txaz;geo.rel=geo.txaz;
for g = 1:nG
    gv''')
s=sub(s,"            dAz_ue =",'''            geo.rx(1:K,g,l)=scaleSNR*amp(:);
            geo.txaz(1:K,g,l)=az_k(:);geo.txel(1:K,g,l)=el_k(:);
            geo.raz(1:K,g,l)=lk.aoa(1,1:K);geo.rel(1:K,g,l)=lk.aoa(2,1:K);
            dAz_ue =''')
s=sub(s,'            % Deep urban',"""            error('missing ray in audited cache')
            % Deep urban""")
(D/'make_scene.m').write_text(s)
# Keep reported metrics on the original PHY as a within-run control.
s=(P/'run_prob.m').read_text()
s=sub(s,'q=1;t=0;',"""held=[];beamTime=-inf;logBeam=zeros(0,4);q=1;t=0;""")
s=sub(s,'previousServing=s;s=target;', 'held=[];beamTime=-inf;previousServing=s;s=target;')
s=sub(s,"   [z,R]=radar_observation", """   % Block prior at the first available instant. Never feed this block's z into it.
   if isempty(held) || i==1
    if isempty(tracker.kf), held=[];else
     angles0=paper_route_tracker('beam',tracker,G(s,:),t,cfg);held=angles0(1:2);beamTime=tracker.time;
    end
   end
   [z,R]=radar_observation""")
s=sub(s,' if record,segments(end+1,:)',""" if serving==0 || isempty(held)
  logBeam(end+1,:)=[NaN NaN NaN 0];
 else
  assert(beamTime<t);logBeam(end+1,:)=[held(:)' beamTime s];
 end
 if record,segments(end+1,:)""")
s=sub(s,'rec.hoT=','rec.beams=logBeam;rec.hoT=')
(D/'run_prob.m').write_text(s.rstrip()+'\n')
s=(P/'run_radio.m').read_text()
s=sub(s,'q=1;t=0;',"""held=[];beamTime=-inf;logBeam=zeros(0,4);q=1;t=0;""")
s=sub(s,'previousServing=s;s=target;', 'held=[];beamTime=-inf;previousServing=s;s=target;')
s=sub(s,'                [z,R]=radar_observation',"""                if isDist && (i==1 || isempty(held)) && trackCell==s && ~isempty(kf)
                    prior=cfg;prior.dT=t-trackTime;
                    temp=kf_polar('predict',kf,prior);held=temp(1:2);beamTime=trackTime;
                end
                [z,R]=radar_observation""")
s=sub(s,"                    condition=distances+cfg.dOffset<distances(s);condition(s)=false;", """                    if cfg.use3d
                        % Eq. 7/8: include the KF elevation estimate in all distances.
                        xyz=[estPos;G(s,3)+x(3)*sin(x(2))];
                        distances=sqrt(sum((G-xyz').^2,2));
                        assert(abs(distances(s)-abs(x(3)))<1e-7);
                    end
                    condition=distances+cfg.dOffset<distances(s);condition(s)=false;""")
s=sub(s,'    if record,segments(end+1,:)',"""    if serving==0 || (isISAC && isempty(held))
        logBeam(end+1,:)=[NaN NaN NaN 0];
    elseif isISAC
        assert(beamTime<t);logBeam(end+1,:)=[held(:)' beamTime s];
    else
        vec=sc.codebookAngles(:,cfg.resource.measuredBeam(s));logBeam(end+1,:)=[vec(1)+sc.gNBpsi(s) vec(2) NaN s];
    end
    if record,segments(end+1,:)""")
s=sub(s,'rec.hoT=', 'rec.beams=logBeam;rec.hoT=')
(D/'run_radio.m').write_text(s)
s=(L/'common/account_throughput_profile.m').read_text().replace('function m=account_throughput_profile','function m=payload')
s=sub(s,'tot=zeros(1,8);','tail=zeros(1,4);tot=zeros(1,8);')
s=sub(s,' tot=tot+',""" tail=tail+[sum(w.*(ber>1e-2)),sum(w.*(ber>1e-3)),sum(w.*(~logical(segments(:,5)))),sum(w)]*phy.tbs;
 tot=tot+""")
s=sub(s,'if tot(2)==0',"""assert(abs(tail(4)-tot(2))<.01);
m.b2=100*tail(1)/tot(2);m.b3=100*tail(2)/tot(2);m.noLOS=100*tail(3)/tot(2);
assert(m.BER+1e-10>=(.009*m.b2+.001*m.b3)/100)
if tot(2)==0""")
(D/'payload.m').write_text(s)
# Coherent channel using cached delays and displacement toward the source.
s=(D/'make_scene.m').read_text()
s=sub(s,'geo.cacheIndex=pIdx;',"""geo.cacheIndex=pIdx; geo.coh=complex(zeros(8,nG,nb)); geo.cohH=h_snr;""")
s=sub(s,'    hg  = complex(zeros(NT, nb));','    hg  = complex(zeros(NT, nb));hc=hg;')
s=sub(s,"            hg(:,l) = scaleSNR * (conj(A_tx) * (amp .* rxG).');", """            hg(:,l) = scaleSNR * (conj(A_tx) * (amp .* rxG).');
            % phase is positive path delay; +dp.uArr shortens the path.
            ac=abs(amp).*exp(1j*(-lk.ph(1:K)+(2*pi*cfg.fc/299792458)*(dp.'*uArr)));
            geo.coh(1:K,g,l)=scaleSNR*ac(:);
            hc(:,l)=scaleSNR*(conj(A_tx)*(ac.*rxG).');""")
s=sub(s,'    h_snr(:, g, :) = single(hg);',"""    h_snr(:, g, :) = single(hg);geo.cohH(:,g,:)=single(hc);""")
(D/'make_scene.m').write_text(s)
for file in ['run_prob.m','run_radio.m']:
 s=(D/file).read_text()
 var='pos' if 'prob' in file else 'estPos'
 s=sub(s,'held=[];beamTime=-inf;previousServing=s;',"""held=[];beamTime=-inf;
  if cfg.xn && ~isempty(transfer)
   dxyz=transfer(1:3)-G(target,:)';held=[atan2(dxyz(2),dxyz(1));atan2(dxyz(3),norm(dxyz(1:2)))];beamTime=transfer(4);
  end
  previousServing=s;""")
 if 'prob' in file:
  s=sub(s,'if isempty(tracker.kf), held=[];else','if ~isempty(tracker.kf)')
  s=sub(s,'    eventReasons(end+1,1)=decision.reason;',"""    transfer=[pos;G(s,3)+tracker.kf.x(3)*sin(tracker.kf.x(2));t];
    eventReasons(end+1,1)=decision.reason;""")
 else:
  s=sub(s,'                k=size(events,1)+1;',"""                transfer=[];
                if isDist,transfer=[estPos;G(s,3)+kf.x(3)*sin(kf.x(2));t];end
                k=size(events,1)+1;""")
 (D/file).write_text(s)
