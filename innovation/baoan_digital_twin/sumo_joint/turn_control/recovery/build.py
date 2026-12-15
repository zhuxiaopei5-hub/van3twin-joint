from pathlib import Path


def extend(src, replace):
    code = (Path(__file__).parent / "policy.inc").read_text()
    src = replace(
        src, "  untilBlock.fill(10.);", "  untilBlock.fill(10.); untilClear.fill(10.);"
    )
    src = replace(
        src,
        "      if(!(maskNow&bit)&&(maskNext&bit))",
        """      if((maskNow&bit)&&!(maskNext&bit))
        untilClear[i]=std::min(untilClear[i],observed+.1*j-Now());
      if(!(maskNow&bit)&&(maskNext&bit))""",
    )
    src = replace(
        src,
        "uint32_t RecordCommon(uint32_t req){",
        code + "\nuint32_t RecordCommon(uint32_t req){",
    )
    src = replace(
        src,
        "  if(!tapePath.empty())req=requestMask;",
        """  if(!tapePath.empty())req=requestMask;
  if(live && (mode&262144))req=RiskPoll(req);""",
    )
    src = replace(
        src,
        "  bool hold=Usable(anchor);",
        """  bool hold=Usable(anchor);
  bool leave=(mode&524288) && hold && (Shadow(anchor)||(maskNow && untilBlock[anchor]<.45));""",
    )
    src = replace(
        src,
        "    if(hold && i!=anchor){",
        """    if(leave && i==anchor)cost+=220;
    if(leave && i!=anchor && Confirmed(i) && rssi[i]>=-68.)cost+=45;
    else if(hold && i!=anchor){""",
    )
    return replace(
        src,
        "    m.count=(m.count&~(7u<<18))|(k<<18);\n    // Allow repair",
        """    if(mode&1048576)k=Restore(site,k,m);
    m.count=(m.count&~(7u<<18))|(k<<18);
    // Allow repair""",
    )
