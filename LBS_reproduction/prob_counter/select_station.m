function [c,continuation]=select_station(G,serving,pos,heading,man,cfg,ready,current)
% Use a stable entry axis to avoid skipping a whole street on a noisy
% heading. A turn pointing away from observed motion is not extrapolated.
c=0;continuation=(man==1);
if man==1
    h=heading;
else
    if ~ready,return;end
    signTurn=5-2*man;
    delta=atan2(sin(current-heading),cos(current-heading));
    continuation=abs(delta)<cfg.target.completedTurnCone;
    if continuation
        h=heading;
    elseif signTurn*delta>0
        h=heading+signTurn*pi/2;
    else
        return
    end
end
v=G(:,1:2)-pos(:).'; along=v*[cos(h);sin(h)];
cross=abs(v*[-sin(h);cos(h)]);
valid=along>0 & cross<=along*tan(cfg.target.directionCone) & along<=cfg.blockLen;
valid(serving)=false;
valid=valid & cross<=cfg.roadWidth+cfg.imm.turnRadius;
d2=sum(v.^2,2)+(G(:,3)-cfg.hUE).^2; d2(~valid)=Inf;
[best,c]=min(d2); if ~isfinite(best),c=0;end
end
