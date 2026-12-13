function transition=imm_transition(cfg)
%IMM_TRANSITION Scale the configured Markov transition to elapsed time.
transition=cfg.imm.Pi;
ratio=cfg.dT/cfg.tracking.referencePeriod;
if abs(ratio-1)<1e-12
    return;
end
eigenvalue=transition(1,1)-transition(1,2);
symmetric=eigenvalue*eye(3)+(1-eigenvalue)*ones(3)/3;
if norm(transition-symmetric,'fro')<1e-12 && eigenvalue>0
    factor=eigenvalue^ratio;
    transition=factor*eye(3)+(1-factor)*ones(3)/3;
else
    transition=real(expm(logm(transition)*ratio));
end
end
