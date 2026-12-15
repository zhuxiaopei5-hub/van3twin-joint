// One feedback period is 0.1 s. Project through about two block airtimes,
// clipping changes to keep a single noisy reading from driving a long grant.
void CoverageGrant(Message& m,uint32_t n,uint32_t tick)const{
  uint32_t k=(m.count>>18)&7u,code=0;
  if(n && (mode&(16777216|33554432))){
    bool backup=false;
    for(uint32_t i=2;i<=6;++i)
      if(i!=n && Confirmed(i) && rssi[i]>=-67.5)backup=true;
    double db=rssi[n],fall=std::clamp(slope[n],-.8,0.);
    double outlook=db+3*fall;
    bool isolated=!backup && !Shadow(n) && untilBlock[n]>.35;
    bool fresh=LinkAge(n)<=.15;
    bool risk=isolated && db>=-68.3 && db<=-64. && outlook<=-66.25;
    if((mode&16777216) && isolated){
      if(fresh && risk && outlook>=-68.55 && appStop-Now()>.36){
        // Open one short grant before the weak-link hold. Only the RSU
        // can admit it, subject to generation, outstanding repairs and budget.
        k=std::max(k,1u);
        if(db>=-66. && outlook>=-67.35 && streak[n]>=2 && appStop-Now()>.55)
          k=std::max(k,std::min(proposal,2u));
      }
      if(db< -66. && (LinkAge(n)>.18 || (outlook< -68.55 && fall<-.05))){
        k=0;
        m.count&=~(7u<<24);
      }
      if(db< -66.5 || outlook< -67.)m.count&=~(1u<<21);
      m.count=(m.count&~(7u<<18))|(k<<18);
    }
    if((mode&33554432)&&isolated&&fresh&&db< -66.5&&!(m.count&(1u<<21))){
      // Receiver asks for a bounded margin on small repair-only requests.
      m.count|=1u<<28;
    }
    // Isolated, very weak links can lose most of a repair batch. Reserve
    // the existing repair-only opportunity, never increase its frame cap.
    if((mode&33554432)&&isolated&&LinkAge(n)<=.30&&db<=-68.2&&
       !(m.count&(1u<<21)) && appStop-Now()<6.){
      m.count|=1u<<27;
    }
    if((mode&33554432)&&risk&&fresh&&k&&db<=-66.4&&
       (fall<-.05 || streak[n]<3) && outlook>=-68.55 && appStop-Now()>.36){
      code=(outlook< -67.5 || db< -67.)?2u:1u;
      // No speculative long refill after asking for stronger protection.
      m.count&=~(7u<<24);
      m.count=(m.count&~(7u<<18))|(std::min(k,2u)<<18);
    }
  }
  if(mode&33554432){
    NS_ABORT_MSG_IF(tick>=(1u<<17),"coverage sequence overflow");
    m.seq=(tick<<15)|(code<<13)|(m.seq&8191);
  }
}
