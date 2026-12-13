function metrics=poor_link_metrics(segments)
%POOR_LINK_METRICS Same physical BER cutoff for every compared method.
% Interrupted time is also counted in the longest unavailable-or-poor spell,
% preventing repeated handovers from artificially hiding a prolonged outage.
run=0;connectedRun=0;longest=0;longestConnected=0;poor=0;interrupted=0;
for k=1:size(segments,1)
 dt=segments(k,2)-segments(k,1);isInt=segments(k,3)==0;
 isPoor=~isInt && segments(k,6)>1e-2;
 if isInt || isPoor,run=run+dt;else,run=0;end
 if isPoor,connectedRun=connectedRun+dt;poor=poor+dt;else,connectedRun=0;end
 if isInt,interrupted=interrupted+dt;end
 longest=max(longest,run);longestConnected=max(longestConnected,connectedRun);
end
metrics=struct('poorConnectedSeconds',poor,'interruptedSeconds',interrupted, ...
 'longestPoorConnectedSeconds',longestConnected,'longestPoorOrInterruptedSeconds',longest);
end
