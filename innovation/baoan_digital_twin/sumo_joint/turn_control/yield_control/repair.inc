// All fields live at the RSU. Only PC5 feedback and its own grant history
// enter the estimate. A deficit reduction is evidence of service, not an ACK.
bool yieldRepair=false, yieldQueue=false;
struct Sample {
  unsigned missing=0, sent=0, site=0;
  double when=0.;
};
std::array<Sample,512> historyRepair{};
double MarginMs(unsigned base,unsigned frames) const {
  const unsigned id=sourceId[base/sourceK];
  NS_ABORT_MSG_IF(id<2,"Missing source identity for repair");
  return firstMs+(id-2)*periodMs+1000.-Now()*1000.
    -(2.+prepMs+recoveryMs+frames*serviceUs/1000.);
}
double ReturnRate(unsigned base,unsigned deficit,unsigned site) const {
  const auto &last=historyRepair[base/sourceK];
  if(!last.sent || last.site!=site || Now()-last.when>.60)return -1.;
  return std::clamp((double(last.missing)-deficit)/last.sent,0.,1.);
}
// Waiting two reports forfeits a feasible deadline. Also expedite a small
// finishing batch when the previous attempt has just made progress.
bool Immediate(const Message &m) const {
  const auto base=(m.last&511)*sourceK, miss=(m.seq>>3)&1023;
  if(base>=issuedEnd || !miss || miss>320)return false;
  const double margin=MarginMs(base,miss);
  return (margin>=0. && margin<210.) ||
         @SMALL@;
}
unsigned Price(unsigned base,unsigned miss,unsigned ask,unsigned used,unsigned site) const {
  const double margin=MarginMs(base,used+miss);
  const double rate=ReturnRate(base,miss,site);
  if(margin>=0. && miss+used<=320){
    // Keep a feasible repair but do not buy parity beyond its deadline.
    return std::min(ask,miss+unsigned(margin*1000./serviceUs));
  }
  // A late repair can still unblock the next report. Avoid repeated
  // full-size bursts on links showing no progress, without dropping debt.
@LATE@
}
