function data=global_maneuver_case(cfg,scenario,seed)
%GLOBAL_MANEUVER_CASE Physical test generator; rotation never enters inference.
c=cfg;c.meas.sigTheta=c.meas.sigTheta*scenario.noiseScale;c.meas.sigPhi=c.meas.sigPhi*scenario.noiseScale;
c.meas.sigD=c.meas.sigD*scenario.noiseScale;c.meas.sigV=c.meas.sigV*scenario.noiseScale;
data=paper_maneuver_case(c,scenario,seed);
a=scenario.rotation;Q=[cos(a),-sin(a);sin(a),cos(a)];
g=[scenario.translation(:);cfg.hUE-scenario.height];
shape=size(data.position);data.position=reshape(Q*reshape(data.position,2,[])+g(1:2),shape);
data.velocity=reshape(Q*reshape(data.velocity,2,[]),shape);
data.Z(1,:,:)=atan2(sin(data.Z(1,:,:)+a),cos(data.Z(1,:,:)+a));
data.initialObservation(1)=atan2(sin(data.initialObservation(1)+a),cos(data.initialObservation(1)+a));
data.g=g.';
end
