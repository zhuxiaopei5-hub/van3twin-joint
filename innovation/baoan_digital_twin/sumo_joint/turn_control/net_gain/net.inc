// Expected loss is a bounded proxy in frames per 600-frame block, not a
// calibrated PER. Use only the probe history and the latest geometry cue.
uint32_t anchor=0,previous=0;
double anchorTime=-100, weakSince=-1;
double LossCost(uint32_t n)const{
  double change=20*std::log10(Range(n,-LinkAge(n))/ArcRange(n,.6));
  double db=rssi[n]+.20*slope[n]+std::clamp(change,-.6,.6);
  double risk=0;
  if(mode&4){
    if(Blocked(n))risk=100.;
    if(untilBlock[n]<.85)risk=140.*(.85-untilBlock[n])/.85;
  }
  return 600./(1.+std::exp((db+69.)/1.55))+risk+30.*(LinkAge(n)>.18);
}
bool Usable(uint32_t n)const{
  return n && LinkAge(n)<.35 && rssi[n]>-85;
}
uint32_t NetSelect(){
  uint32_t best=0;
  double score=1e9;
  bool hold=Usable(anchor);
  for(uint32_t i=2;i<=6;i++){
    if(!Usable(i))continue;
    double cost=LossCost(i);
    // When the incumbent expires, do not return to an old, deeply
    // faded measurement while waiting for the next probe.
    if(i!=anchor && LinkAge(i)>.20 && rssi[i]<-67.5)continue;
    if(hold && i!=anchor){
      // A stale or deeply faded challenger cannot justify a proactive move.
      if(LinkAge(i)>.15 || rssi[i]<-66.5)continue;
      double penalty=115.+60.*(streak[i]<2)+70.*(i==previous && Now()-anchorTime<1.5);
      cost+=penalty;
    }
    if(cost<score){score=cost;best=i;}
  }
  if(best && best!=anchor){previous=anchor;anchor=best;anchorTime=Now();}
  return best;
}
uint32_t NetLimit(uint32_t n, uint32_t k){
  if(!n)return 0;
  double db=rssi[n], trend=Level(n,.6)-db;
  if(db< -67.6 || (db< -66.5 && slope[n]<-.25) || LinkAge(n)>.25){
    if(weakSince<0)weakSince=Now();
    if(Now()-weakSince<.45)return 0;
  }else weakSince=-1;
  if(LinkAge(n)>.18 || db< -67.5 || Blocked(n))k=1;
  else if(db< -64 && (slope[n]<-.65 || trend<-.3))k=std::min(k,3u);
  else if(db>=-66 && streak[n]>=2 && slope[n]>=-.5 && !useTurn)k=std::max(k,3u);
  // A one-second grant must survive a modest power dip. Shorten it when
  // the safety margin is already eroding, including right after handover.
  if(db< -64.5 || (db< -63. && slope[n]<-.35) || Now()-anchorTime<.4)
    k=std::min(k,3u);
  if(db< -65.5 && slope[n]<-.25)k=std::min(k,1u);
  if((mode&4) && untilBlock[n]<1.)
    k=std::min(k,uint32_t(std::max(1.,std::floor((untilBlock[n]-.05)/(610*serviceUs/1e6)))));
  return k;
}
