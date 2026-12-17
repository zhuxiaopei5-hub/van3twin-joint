"""Independent weak-coverage trials, never linked into the main evaluation."""


def extend(src, deadline, replace):
    # These two low bits are idle in the branch with NetSelect + rate enabled.
    src = replace(
        src,
        "bool Confidence()const",
        """uint32_t RadioTrial()const{
  return (mode&(1u<<31)) && (mode&2u) ? ((mode>>3)&3u) : 0u;
}
bool Confidence()const""",
    )
    src = replace(
        src,
        "if(Confidence() && streak[i]<2",
        "if((Confidence() || RadioTrial()==1) && streak[i]<2",
    )
    src = replace(
        src,
        "    if((mode&33554432)&&risk&&fresh&&k&&db<=-66.4&&",
        """    // Protect a fresh first transmission during a severe isolated fade.
    if(RadioTrial()==2 && isolated && fresh && db<=-68.2 && k && appStop-Now()>.36){
      code=2;
      m.count&=~(7u<<24);
      m.count=(m.count&~(7u<<18))|(1u<<18);
    }else if((mode&33554432)&&risk&&fresh&&k&&db<=-66.4&&""",
    )
    deadline = replace(deadline, "5u*deficit+8u", "(RadioTrial()==3?2u:5u)*deficit+8u")
    # Bit 18 selects polling only on the live reference. Here the probe tape
    # is fixed. Use this bit for a separate arm, never on the live producer.
    deadline = replace(
        deadline,
        " uint32_t RepairBatch(Message m){",
        r"""
 uint32_t priorSite=0, priorBase=0, priorMissing=0, priorTake=0;
 double priorRepairAt=-1.;
 uint32_t RepairBatch(Message m){""",
    )
    deadline = replace(
        deadline,
        "     uint32_t take=std::min(ask,room-used);",
        r"""
     // The previous 320-frame command had at least a full airtime to act.
     // Back off once if its feedback shows at most 1% progress. Re-open
     // immediately on a different station, block, or the next report.
     if(!live && (mode&262144) && (mode&2u) && (mode&(1u<<31))){
       const bool same=priorSite==m.target && priorBase==base;
       if((m.count&(1u<<27)) && same && priorTake==320 && Now()-priorRepairAt>=.09
          && Now()-priorRepairAt<=.35 && deficit+3>=priorMissing)
         ask=std::min(ask,64u);
       priorSite=m.target;
       priorBase=base;
       priorMissing=deficit;
       priorTake=std::min(ask,room-used);
       priorRepairAt=Now();
     }
     uint32_t take=std::min(ask,room-used);""",
    )
    return src, deadline
