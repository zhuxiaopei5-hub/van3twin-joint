"""Confidence control over the previous rate policy. Bit zero is idle in NetSelect."""


def extend(src, replace):
    src = replace(
        src,
        "void RateReport(Message& m,uint32_t n)const{",
        r"""
bool Confidence()const{return (mode&(1u<<31)) && (mode&1u);}
std::array<double,7> olderSlope{};
// Require corroboration by two different probes for a directional forecast.
// Carry forward the current level after a reversal or a stale observation.
double Outlook(uint32_t n)const{
  if(streak[n]<3 || LinkAge(n)>.15 || slope[n]*olderSlope[n]<=0.)return rssi[n];
  return rssi[n]+1.5*std::clamp(.5*(slope[n]+olderSlope[n]),-.8,.3);
}
void RateReport(Message& m,uint32_t n)const{""",
    )
    src = replace(
        src,
        "    slope[i]=adjacent?",
        "    olderSlope[i]=adjacent?slope[i]:0.;\n    slope[i]=adjacent?",
    )
    src = replace(
        src,
        "  const double future=rssi[n]+(predict?3.*std::clamp(slope[n],-.8,.3):0.);",
        """  const double trend=rssi[n]+(predict?3.*std::clamp(slope[n],-.8,.3):0.);
  const double centre=Confidence()?Outlook(n):rssi[n];
  // Treat the older, more volatile extrapolation as a guard, not the point estimate.
  const double future=(Confidence() && RateActive())?std::min(centre,trend):trend;""",
    )
    src = replace(
        src,
        "  const bool clear=fresh && !Shadow(n)",
        """  if(Confidence() && fresh && ((m.count>>18)&7) && !(m.seq&(3u<<13))){
    // Pay the 24-frame increment only on a vulnerable first transmission.
    if(RateActive()?centre< -66.5:(rssi[n]<-67. && Now()-anchorTime<.45 && streak[n]>=3))
      m.seq|=1u<<13;
  }
  // Stop a multi-block burst into a sustained fade. The existing
  // source clock, parity accounting and per-report repair ceiling still apply.
  if(Confidence() && RateActive() && fresh && centre< -66. && slope[n]<-.35 && olderSlope[n]<-.2){
    if(((m.count>>18)&7)>1)m.count=(m.count&~(7u<<18))|(1u<<18);
    m.count&=~(7u<<24);
  }
  const bool clear=fresh && !Shadow(n)""",
    )
    src = replace(
        src,
        "      double penalty=115.",
        """      // Avoid a round trip on one isolated challenger probe. Do not
      // hold an obstructed, stale or deeply faded incumbent.
      if(Confidence() && streak[i]<2 && Confirmed(anchor) && rssi[anchor]>=-68.
         && rssi[i]-rssi[anchor]<4. && !Closing())continue;
      double penalty=115.""",
    )
    src = replace(
        src,
        "        debtMs=std::max(debtMs,2100u);",
        """        debtMs=std::max(debtMs,Confidence() && finish-(firstMs+oldest*periodMs)/1000.>6.75?1800u:2100u);
      if(Confidence() && quality==1 && work<=4500 && finish-(firstMs+oldest*periodMs)/1000.<=4.65)
        debtMs=std::max(debtMs,2700u);""",
    )
    src = replace(
        src,
        "      finish-=.150; // adjust the estimate only, never the decoder itself",
        """      finish-=.150; // adjust the estimate only, never the decoder itself
    if(Confidence() && spare && ((queueReport>>24)&7u)==3u)
      finish-=.020; // retain about 150 ms of recovery reserve on a medium refill""",
    )
    return src
