// Forecast timestamps share the clock of untilBlock. No future channel samples.
std::array<double,7> untilClear{};
bool Shadow(uint32_t i)const{return maskNow&(1u<<(i-2));}
bool Confirmed(uint32_t i)const{
  return !Shadow(i) && untilBlock[i]>.25 && LinkAge(i)<=.15 && lastProbe[i]>clearedAt[i];
}
// Keep the original number of probes on every tick. Protect healthy slots,
// bring the next candidate into the scan before onset, revisit at reopening.
uint32_t RiskPoll(uint32_t original)const{
  uint32_t chosen=0;
  for(uint32_t slots=original;slots;slots&=slots-1){
    double score=1e9;
    uint32_t best=0;
    for(uint32_t i=2;i<=6;i++){
      auto bit=1u<<(i-2);
      if(chosen&bit)continue;
      double cost=Range(i,.15);
      if(original&bit)cost-=800.;
      if(Shadow(i) && untilClear[i]>.16)cost+=2000.;
      else if(Shadow(i))cost-=450.;
      else if(untilBlock[i]<.25)cost+=900.;
      else if(clearedAt[i]>0 && Now()-clearedAt[i]<1.25)cost-=500.;
      if(cost<score){score=cost;best=bit;}
    }
    chosen|=best;
  }
  return chosen;
}
double linkSilence=-10.;
uint32_t Restore(uint32_t n,uint32_t k,Message &m){
  if(!n){linkSilence=Now();return 0;}
  if(Shadow(n)||untilBlock[n]<.25){
    m.count&=~(7u<<24);
    if(Shadow(n)&&rssi[n]<-67.)return 0;
    return std::min(k,1u);
  }
  if(!Confirmed(n))return k;
  // One short grant can bypass the 450 ms weak-link hold after an opening.
  if((Opening(n)||Now()-linkSilence<.35)&&rssi[n]>=-68.5&&slope[n]>=-.25)k=std::max(k,1u);
  if(untilBlock[n]<1.){
    m.count&=~(7u<<24);
    double safe=std::floor((untilBlock[n]-.05)/(610*serviceUs/1e6));
    k=std::min(k,uint32_t(std::max(1.,safe)));
  }
  return k;
}
