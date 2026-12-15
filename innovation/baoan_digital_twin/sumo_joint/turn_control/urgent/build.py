from pathlib import Path


def extend(src, replace):
    code = (Path(__file__).parent / "policy.inc").read_text()
    src = replace(
        src,
        '   decoded.insert(base);Log("DECODE_DONE",0,m);',
        '   lastCompletion=Now();decoded.insert(base);Log("DECODE_DONE",0,m);',
    )
    src = replace(src, "uint32_t NetSelect(){", code + "\nuint32_t NetSelect(){")
    src = replace(
        src,
        "    if(leave && i!=anchor && Confirmed(i) && rssi[i]>=-68.)cost+=45;",
        """    if(Escape(i))cost-=50.;
    else if(leave && i!=anchor && Confirmed(i) && rssi[i]>=-68.)cost+=45;""",
    )
    src = replace(
        src,
        "  }else if(site && (mode&2)){",
        """    if(mode&4194304)UrgentGrant(m,site,k);
  }else if(site && (mode&2)){""",
    )
    return replace(
        src,
        "  if(!(mode&4096))return false;",
        """  if((mode&4194304)&&Closing()){waitRepair=-1.;return false;}
  if(!(mode&4096))return false;""",
    )
