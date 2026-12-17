// The client observes only successfully received source frames. Sequence gaps
// estimate erasures within a block, before any parity recovery.
uint32_t serving=0,seenSeq=0,challenger=0,consistent=0;
double servedAt=-100,changedAt=-100,loss=0;
uint32_t samples=0,peakDebt=0;
// A new block exposes outstanding gaps in preceding blocks. Count only
// receiver knowledge, including FEC recovery, never the sender's queue.
double peakLoss=0;
bool Pressured()const{return peakDebt>=sourceK/10 || ((variant&8192)&&peakLoss>=.10);}
bool Calm()const{return (variant&2048) && !Pressured();}
std::ofstream costLog;
void ObserveDelivery(const Message& m){
  if(m.kind!=1||m.seq>=totalFrames)return;
  if(m.last>unique)peakDebt=std::max(peakDebt,m.last-unique);
  if(m.src!=serving){
    serving=m.src;changedAt=Now();loss=0;samples=0;
  }else if(m.seq>seenSeq && m.seq/sourceK==seenSeq/sourceK){
    uint32_t gap=m.seq-seenSeq;
    double decay=std::exp(-double(gap)/400.);
    loss=decay*loss+(1-decay)*(gap-1.)/gap;
    NS_ABORT_MSG_IF(!std::isfinite(loss)||loss<0||loss>1,"Invalid loss estimate");
    samples+=gap;
    if(samples>=80)peakLoss=std::max(peakLoss,loss);
  }
  seenSeq=m.seq;servedAt=Now();
}
uint32_t StableSite(uint32_t next){
  if(next && next==challenger)++consistent;
  else{challenger=next;consistent=next?1:0;}
  uint32_t result=next;
  double gain=0,cost=0;
  if(next && serving && next!=serving && Now()-servedAt<.50 &&
     LinkAge(serving)<.35 && rssi[serving]>-69 && samples>=80){
    // Approximate a switch's benefit in dB from measured and smoothed power.
    gain=rssi[next]-rssi[serving]+.35*(Margin(next)-Margin(serving));
    double risk=std::max(0.,-65.-rssi[serving]) + std::min(6.,loss*100.);
    double recent=Now()-changedAt<1.2?1.:0.;
    double unconfirmed=consistent<3?1.:0.;
    cost=3.+recent+unconfirmed-risk;
    if(variant&256)cost+=1.5;
    if(variant&512)cost+=1.5*unconfirmed;
    bool healthy=loss<.025 && LinkAge(serving)<.24;
    if((variant&1024)&&Pressured())healthy=false;
    if(Calm())healthy=false;
    if(healthy&&gain<cost)result=serving;
  }
  costLog<<Now()<<','<<serving<<','<<servedAt<<','<<samples<<','<<loss<<','<<next<<','<<result<<','<<consistent<<','<<gain<<','<<cost<<','<<peakDebt<<','<<peakLoss<<'\n';
  return result;
}

// A long grant cannot be recalled after the channel deteriorates.
void GuardGrant(uint32_t site){
  if(!site||!Pressured())return;
  if((variant&16384)&&site==serving&&samples>=80&&Now()-servedAt<.50&&loss>.02)
    proposal=1;
  if((variant&32768)&&rssi[site]<-67.5)proposal=1;
}
