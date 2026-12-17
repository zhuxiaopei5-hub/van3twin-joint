from pathlib import Path
s=Path('../link_validation/run_prob.m').read_text().replace('run_prob(geo,sc,cfg,phy,K,record)','forced_track(geo,sc,cfg,phy,K,record,plan)')
i=s.index('   allowed=');j=s.index('   if candidate>0\n    transfer=',i)
s=s[:i]+'''   % Offline schedule intervention. The tracker itself still sees only the active radar.
   event=size(events,1)+1;
   if event<=size(plan,1) && abs(t-plan(event,1))<tol
    assert(strcmp(state,'conn') && t-lastHO>=cfg.handover.minInterval);
    candidate=plan(event,2);assert(candidate~=s);
   end
'''+s[j:]
s=s[:s.index('    eventReasons(end+1')]+s[s.index('    k=size(events,1)'):]
i=s.index("  if isempty(tracker.kf),snr=");j=s.index("  los=geo.los",i)
s=s[:i]+'''  % SNR/BER are scored after tracking by the frozen beams() and payload().
  snr=0;ber=0;bler=0;
'''+s[j:]
s=s[:s.index('tracker=paper_route_tracker(\'finish\',tracker);blocks=')]+'''assert(size(events,1)==size(plan,1)&&all(events(:,3)<geo.T));
res.rec.segments=segments;res.rec.beams=logBeam;res.events=events;
end
'''
Path('forced_track.m').write_text(s)
