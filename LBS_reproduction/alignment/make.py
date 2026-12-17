"""Generate local runners against the frozen implementation. Never write to the reference tree."""
from pathlib import Path
import hashlib
D=Path(__file__).resolve().parent
L=D.parent/'lbs_handover/L2_tracking'
def load(name,sig):
    f=(L/(name+'.m')).read_bytes()
    assert hashlib.sha256(f).hexdigest()==sig
    return f.decode()
def sub(s,x,y):
    assert s.count(x)==1,x
    return s.replace(x,y)
s=load('simulate_resource_baseline','183ebb2a8bad8d0fa7494ecf2bb2806c06dcfa2d5477968d0809e7c6a3c020e0')
s=sub(s,'simulate_resource_baseline(','run_radio(')
s=sub(s,'a3Since=nan(nG,1); dtc=', 'filtered=[]; a3Since=nan(nG,1); dtc=')
s=sub(s,'power=geo.rsrp_cb(:,l)+geo.rsrpNoise(:,l);','''filtered=filter_ss(filtered,geo.rsrp_cb(:,l)+geo.rsrpNoise(:,l),cfg.alpha);
                power=filtered;''')
s=sub(s,'duration=times(mod(k-1,numel(times))+1);', 'duration=times(k); % one draw per trigger, bounds checked by indexing')
(D/'run_radio.m').write_text(s)
s=load('simulate_ablation_handover','3f94988dc710c30fc56a4c5def92ee5acd0511916d87eca7e39b3adc8dafb489')
s=sub(s,'simulate_ablation_handover(','run_prob(').replace('paper_ablation_policy(', 'map_policy(')
s=sub(s,'geo.TintIsac(mod(k-1,numel(geo.TintIsac))+1)','geo.TintIsac(k)')
(D/'run_prob.m').write_text(s.rstrip()+'\n')
s=load('paper_ablation_policy','a6fc4eb3f3cd5c2a2c88de1bef2b56ae62704ff4ec46c5990fbe138ed834fb2f')
s=sub(s,'paper_ablation_policy(','map_policy(')
s=sub(s,'directionTarget=alignedTarget(G,serving,tracker.position,heading,man,cfg);','''% Estimate travel direction from the displacement of two half-window centroids.
    % This remains defined when the last 0.4 s regression is ill-conditioned.
    [ok,travel]=observed_heading(f,heading,cfg);
    [directionTarget,continuation]=select_station(G,serving,tracker.position,heading,man,cfg,ok,travel);''')
s=sub(s,'if man==1 && f.ready,heading=f.heading;end','% Hold entry axis for consistent candidate selection.')
s=sub(s,'if man==1 && valid','if continuation && valid')
s=s[:s.index('function c=alignedTarget')] + s[s.index('function a=wrap'):]
(D/'map_policy.m').write_text(s)
