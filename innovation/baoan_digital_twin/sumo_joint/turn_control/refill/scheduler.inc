// Reserve one fresh batch for the same AP after the current grant drains.
// This consumes one already received report, with no extra poll or ACK.
void TryRefill(Message m){
  if(m.seq!=feedbackSeq || Now()<nextGrant || m.target!=activeEdge ||
     !CanSend() || confirmed || issuedEnd>=totalFrames)return;
  if((m.last&511)*sourceK+sourceK<issuedEnd)return;
  // The last reported block may still be in flight. Use a newer
  // PC5 observation for any repairs, never count it as decoded here.
  uint32_t maxBlocks=(m.count>>24)&7;
  m.count=(m.count&~(7u<<18))|(std::min(maxBlocks,(m.count>>18)&7u)<<18);
  uint32_t k=GrantFit(m);
  if(!k || !(k=ExitLimit(m,0,k)))return;
  Admit(k);
  m.last=issuedEnd;
  m.count=sourceK*k;
  issuedEnd+=m.count;
  m.kind=5;m.payload=0;
  nextGrant=Now()+.012+k*(sourceK+InitialFromReport(m.seq)+2)*serviceUs/1e6;
  Command(activeEdge,m);
}
void ReserveRefill(const Message& m){
  if(!((m.count>>24)&7) || !activeEdge || activeEdge!=m.target ||
     issuedEnd>=totalFrames || (m.last&511)*sourceK+sourceK<issuedEnd)return;
  double release=(firstMs+int64_t(issuedEnd/sourceK)*periodMs)/1000.;
  double when=std::max(nextGrant,release);
  // Recheck epoch, source generation, byte budget and deadline at firing.
  if(when>Now() && when-Now()<.095 && when-double(m.sent)*1e-9<.100)
    Simulator::Schedule(Seconds(when-Now()+1e-7),&Experiment::TryRefill,this,m);
}

// Suppress a repair-only authorization for at most two feedback periods
// when the OBU has frozen new work. Never retire the missing source block.
double waitRepair=-1.;
bool DeferRepair(const Message& m,bool repair){
  if(!(mode&4096))return false;
  if(!repair || ((m.count>>18)&7) || appStop-Now()<.55){
    waitRepair=-1.;
    return false;
  }
  if(waitRepair<0.)waitRepair=Now();
  if(Now()-waitRepair<.185)return true;
  waitRepair=-1.;
  return false;
}
