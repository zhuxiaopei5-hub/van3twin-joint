// OBU: publish a two-bit risk code in spare feedback bits, without using
// ground truth turn times. Only enter recovery after observed in-turn loss.
uint32_t ExitRisk(uint32_t site)const{
  if(!site||!useTurn||!turnLoss||std::abs(yawRate)>.22)return 0;
  if(rssi[site]<-67.5 || (rssi[site]<-66 && Margin(site)<-.85))return 3;
  if(Margin(site)<-.20||LinkAge(site)>.18)return 2;
  return 1;
}

// RSU: the report is the only source of receiver-side state. Unsent
// repair debt and a decoding time margin are charged against new grants.
std::ofstream exitLog;
uint32_t ExitLimit(const Message& m,uint32_t prefix,uint32_t fit){
  const uint32_t flags=variant>>18, risk=(m.count>>18)&3;
  uint32_t limit=fit, debt=0, pending=0;
  if((m.last&127)*sourceK<issuedEnd){
    debt=(m.seq>>3)&1023;
    pending=debt?1:0;
    for(uint32_t i=0;i<2;++i){
      uint32_t d=(m.last>>(7+10*i))&1023;
      if(d&&((m.count>>(7*i))&127)*sourceK<issuedEnd){debt+=d;++pending;}
    }
  }
  NS_ABORT_MSG_IF(prefix>debt,"repair exceeds reported debt");
  uint32_t reserve=0;
  double slack=appStop-Now()-.012-recoveryMs/1e3;
  uint32_t capacity=std::min(RemainingPackets(),uint32_t(std::max(0.,slack)*1e6/serviceUs));
  if(risk){
    if((flags&1)&&risk>=2)limit=std::min(limit,(flags&8)?5u:3u);
    if((flags&16)&&risk==1)limit=std::min(limit,5u);
    if((flags&2)&&risk==3)limit=0;
    if(flags&4){
      reserve=debt-prefix;
      // One possible extra repair batch on a deteriorating link.
      if(risk>=2)reserve+=std::min(sourceK,160u*std::max(1u,pending));
      if(pending>1)limit=std::min(limit,1u);
      if(reserve){
        while(limit){
          uint32_t n=std::min(totalFrames-issuedEnd,limit*sourceK);
          if(prefix+reserve+n+(n*8+599)/600+2*limit<=capacity)break;
          --limit;
        }
      }
    }
  }
  exitLog<<Now()<<','<<m.seq<<','<<risk<<','<<fit<<','<<limit<<','<<debt<<','
         <<pending<<','<<prefix<<','<<reserve<<','<<capacity<<','<<issuedEnd<<'\n';
  return limit;
}
