// Give each transport block one immutable application sequence number.
// Both the source and its retransmission cache live at the logical RSU.
std::array<bool,512> assigned{};
std::array<int64_t,7> lastPollNs{};
// Same release clock at each AP even when a command was queued on the wire.
// Clocked from actual request generation at the RSU, after PC5 reception.
void ClockProbe(uint32_t n,const Message& m){
  int64_t due=int64_t(m.sent)+1010000+2000000*n;
  due=std::max(due,lastPollNs[n]+1000);
  const auto delay=due-Simulator::Now().GetNanoSeconds();
  NS_ABORT_MSG_IF(delay<0,"Late poll");
  lastPollNs[n]=due;
  Simulator::Schedule(NanoSeconds(delay),&Experiment::Probe,this,n,m.seq);
}
std::array<uint32_t,512> sourceId{}, receivedId{};
void OrderGrant(uint32_t k,uint32_t prefix){
  const uint32_t released=ReleasedFrames()/sourceK;
  NS_ABORT_MSG_IF(maxWaitMs || released>511,"Incompatible queue configuration");
  for(uint32_t j=0;j<k;++j){
    // Estimate completion using this grant only, never its future outcome.
    double finish=Now()+.012+(prefix+(j+1)*610)*serviceUs/1e6;
    if(mode&16384)finish+=recoveryMs/1000.;
    uint32_t oldest=released, choice=released;
    for(uint32_t i=0;i<released;++i){
      if(assigned[i])continue;
      if(oldest==released)oldest=i;
      if(finish <= (firstMs+i*periodMs+1000)/1000.){
        choice=i;
        break;
      }
    }
    // Use otherwise idle positions for the oldest overdue work.
    if(choice==released)choice=oldest;
    NS_ABORT_MSG_IF(choice==released,"Admission before generation");
    const uint32_t serial=issuedEnd/sourceK+j;
    // Limit displacement relative to FIFO in nominal source periods.
    if((mode&32768) && (serial-oldest+1)*periodMs>1000)choice=oldest;
    assigned[choice]=true;
    sourceId[serial]=choice+2; // 0 and 1 reserved by the original protocol
    admission<<Now()<<','<<serial<<','<<choice<<','<<released<<'\n';
  }
}
