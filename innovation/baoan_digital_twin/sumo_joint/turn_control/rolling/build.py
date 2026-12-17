"""Queue growth from current and past grants. Keep the frozen loss mode intact."""


def extend(src, deadline, replace):
    # With NetSelect enabled, bit 3 is unused in the original selector.
    src = replace(
        src,
        "void OrderGrant(uint32_t k,uint32_t prefix){",
        r"""
std::array<double,10> nominalHistory{};
bool Rolling()const{return (mode&(1u<<31)) && (mode&2u) && (mode&8u);}
void OrderGrant(uint32_t k,uint32_t prefix){""",
    )
    src = replace(
        src,
        "    const bool spare=periodMs>12.+610.*serviceUs/1000.;",
        r"""
    const bool spare=periodMs>12.+610.*serviceUs/1000.;
    const double nominal=finish; // before the report-specific reserve correction""",
    )
    src = replace(
        src,
        "      if(finish>appStop)choice=oldest;",
        r"""
      if(Rolling()){
        // Growth relative to the generation clock, measured over ten positions.
        // No future grants or decode times are available at the RSU.
        double &prior=nominalHistory[serial%nominalHistory.size()];
        const double growth=serial<nominalHistory.size()?0.:
          finish-prior-nominalHistory.size()*periodMs/1000.;
        prior=nominal;
        if(!spare && growth>.900 && headAge<=8.5 && loss)debtMs=3000;
        if(spare && j>0 && growth>.600 && headAge>4.3)debtMs=0;
      }
      if(finish>appStop)choice=oldest;""",
    )
    # Supplemental recovery runs use a separate mode. Bit 18 is inactive on
    # fixed probe tapes. Reproduce the previous stall arm for comparison.
    deadline = replace(
        deadline,
        " uint32_t RepairBatch(Message m){",
        r"""
 uint32_t prevStation=0, prevBlock=0, prevNeed=0, prevRepair=0;
 double prevRepairAt=-1.;
 uint32_t RepairBatch(Message m){""",
    )
    deadline = replace(
        deadline,
        "     uint32_t take=std::min(ask,room-used);",
        r"""
     if(!live && (mode&262144) && (mode&2u) && (mode&(1u<<31))){
       const bool same=prevStation==m.target && prevBlock==base;
       const double elapsed=Now()-prevRepairAt;
       if((m.count&(1u<<27)) && same && prevRepair==320 &&
          elapsed>=.09 && elapsed<=.35 && deficit+3>=prevNeed){
         // A large outstanding deficit needs a less aggressive reduction.
         const uint32_t cap=Rolling()?std::clamp((deficit+1)/2,96u,256u):64u;
         if(!(mode&16u))ask=std::min(ask,cap);
         else if(deficit==prevNeed)ask=std::min(ask,64u);
       }
       // Spend a bounded margin only when the latest full batch is
       // making progress but less than one frame in five was recovered.
       if((mode&16u) && (m.count&(1u<<27)) && same && prevRepair==320 &&
          elapsed>=.09 && elapsed<=.35 && prevNeed>deficit &&
          prevNeed-deficit<64 && deficit<64)
         ask=std::min(byTime-used,7u*deficit+8u);
       prevStation=m.target;
       prevBlock=base;
       prevNeed=deficit;
       prevRepair=std::min(ask,room-used);
       prevRepairAt=Now();
     }
     uint32_t take=std::min(ask,room-used);""",
    )
    return src, deadline
