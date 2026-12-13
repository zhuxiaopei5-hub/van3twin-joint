function result=paper_track_case(data,cfg)
%PAPER_TRACK_CASE Causal reference inference; no truth enters this routine.
f=paper_imm_ekf('init',data.initialObservation,data.R,cfg);
nb=size(data.Z,3);result.p=zeros(3,4,nb);result.x=zeros(6,4,nb);
result.blockP=zeros(3,nb);result.blockX=zeros(6,nb);result.update=false(4,nb);
sequential=isfield(cfg.paper,'updateMode') && strcmp(cfg.paper.updateMode,'sequential_elapsed');
previousTime=-cfg.dT;
for l=1:nb
    if ~sequential,b=paper_imm_ekf('begin',f,cfg);end
    for i=1:4
        update=data.Z(4,i,l)<-cfg.tracking.recedingThreshold;
        if sequential
            step=cfg;step.dT=data.t(i,l)-previousTime;
            out=paper_imm_ekf('step',f,data.Z(:,i,l),data.R,step,update);f=out{1};
            previousTime=data.t(i,l);
        else
            out=paper_imm_ekf('observe',b,data.Z(:,i,l),data.R,update);b=out{1};
        end
        result.x(:,i,l)=out{2};result.p(:,i,l)=out{3};result.update(i,l)=update;
    end
    if ~sequential,out=paper_imm_ekf('finish',b);f=out{1};end
    result.blockX(:,l)=out{2};result.blockP(:,l)=out{3};
end
end
