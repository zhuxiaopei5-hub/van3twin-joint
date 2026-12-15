"""Extend the age controller without changing the NIC, source or observation clocks."""


def extend(src, replace):
    src = replace(
        src,
        "void OrderGrant(uint32_t k,uint32_t prefix){",
        r"""
// At low offered load only accelerate when the source queue is backlogged.
bool RateActive()const{
  return (mode&(1u<<31)) && periodMs<=12.+610.*serviceUs/1000.;
}
// Vehicle side. Two unused high bits of the 32-byte PC5 message identify
// the coverage class. No access to arrivals, future samples or the RSU queue.
void RateReport(Message& m,uint32_t n)const{
  if(!(mode&(1u<<31)) || !n)return;
  const bool predict=mode&(1u<<17);
  const double future=rssi[n]+(predict?3.*std::clamp(slope[n],-.8,.3):0.);
  const bool fresh=LinkAge(n)<=.15 && streak[n]>=2 && lastProbe[n]>clearedAt[n];
  const bool clear=fresh && !Shadow(n) && (!predict || untilBlock[n]>.35);
  if(clear && future>=-65.5 && rssi[n]>=-66. && !(m.seq&(3u<<13))){
    m.count|=1u<<29;
    if(RateActive() && Now()-anchorTime>.25 && ((m.count>>18)&7) && !((m.count>>24)&7))
      m.count|=1u<<24;
  }else if(RateActive() && (!clear || future< -67.)){
    m.count|=2u<<29;
    m.count&=~(7u<<24);
    if(future< -67. && ((m.count>>18)&7)){
      m.count=(m.count&~(7u<<18))|(1u<<18);
      // Reserve redundancy only on a weak, recently measured link.
      if(fresh && !(m.seq&(3u<<13)))m.seq|=1u<<13;
    }
  }
}
// Use the received report and the RSU backlog at admission. Five ms covers
// the 1 ms wire hop, 2.871 ms preparation and feedback transit allowance.
// This controls the inter-grant interval, never the radio service time.
double GrantGuard(uint32_t blocks)const{
  if(!(mode&(1u<<31)))return .012;
  const uint32_t quality=(queueReport>>29)&3u;
  const uint32_t backlog=ReleasedFrames()/sourceK-issuedEnd/sourceK+blocks;
  if(quality==1 && backlog>=2)return .005;
  if(quality==2)return .020;
  return .012;
}

void OrderGrant(uint32_t k,uint32_t prefix){""",
    )
    src = replace(
        src,
        "       CoverageGrant(m,m.target,seq);",
        "       CoverageGrant(m,m.target,seq);\n       RateReport(m,m.target);",
    )
    src = replace(src, "nextGrant=Now()+.012+k*", "nextGrant=Now()+GrantGuard(k)+k*")
    src = replace(
        src, "nextGrant=Now()+.012+(prefix", "nextGrant=Now()+GrantGuard(k)+(prefix"
    )
    return replace(
        src,
        "    if((mode&32768) && (serial-oldest+1)*periodMs>debtMs)choice=oldest;",
        """    if(RateActive()){
      const auto quality=(queueReport>>29)&3u;
      const auto work=(released-serial)*periodMs;
      // Prioritize still feasible blocks during a clear interval, but
      // stop borrowing positions near the deadline or under heavy debt.
      if(quality==1 && appStop-Now()>9. && work<=6000)
        debtMs=std::max(debtMs,2100u);
      if(quality==2 && work>4500)debtMs=0;
    }
    if((mode&32768) && (serial-oldest+1)*periodMs>debtMs)choice=oldest;""",
    )
