// The last received PC5 report for THIS grant. Both immediate and delayed
// grants set it at admission. Never inspect the vehicle's live signal arrays.
uint32_t queueReport=0;
uint32_t LimitAdvance(uint32_t chosen,uint32_t oldest,uint32_t released,uint32_t serial)const{
  uint32_t aheadMs=1000;
  if(mode&131072){
    // The existing refill flag requires fresh, stable power, no current
    // blockage and no predicted onset within 350 ms. ExitRisk uses bits 22-23.
    const auto refill=(queueReport>>24)&7u;
    const auto exitRisk=(queueReport>>22)&3u;
    const uint32_t backlog=(released-serial)*periodMs;
    if(refill && !exitRisk && backlog>1000 && backlog<=4000)
      aheadMs=refill>=7 ? 3000 : 2000;
  }
  return chosen>serial && (chosen-serial)*periodMs>aheadMs ? oldest : chosen;
}
