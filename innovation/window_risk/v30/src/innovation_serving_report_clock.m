function acquired=innovation_serving_report_clock(delivery,cfg)
c=cfg.innovation;k=floor((delivery-c.servingDelay-c.servingPhase)/c.servingPeriod+1e-10);acquired=-inf;
while k>=0
 a=c.servingPhase+k*c.servingPeriod;[~,ready]=innovation_next_ul(a+c.servingDelay,cfg);
 if ready<=delivery+1e-10,acquired=a;return;end
 k=k-1;
end
end
