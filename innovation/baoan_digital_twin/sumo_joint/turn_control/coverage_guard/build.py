"""Add per-grant first-pass coding to both the immediate and delayed paths."""

from pathlib import Path


def extend(src, link, deadline, replace):
    code = (Path(__file__).parent / "policy.inc").read_text()
    src = replace(
        src,
        "void ScheduleCommon(Message &m){",
        code + "\nvoid ScheduleCommon(Message &m){",
    )
    src = replace(
        src,
        "       ScheduleCommon(m);",
        """       ScheduleCommon(m);
       CoverageGrant(m,m.target,seq);""",
    )
    src = replace(
        src,
        "   if(initialParity>=0)return uint32_t(initialParity);",
        """   if(mode&33554432){
     auto code=(seq>>13)&3u;
     NS_ABORT_MSG_IF(code==3,"Invalid FEC tier");
     return code==2?64u:(code==1?32u:8u);
   }
   if(initialParity>=0)return uint32_t(initialParity);""",
    )
    # queueReport is captured from the triggering PC5 message on both paths.
    src = replace(
        src, "uint32_t queueReport=0;", "uint32_t queueReport=0, grantParity=8;"
    )
    assert src.count("queueReport=m.count;") == 2
    src = src.replace(
        "queueReport=m.count;",
        "queueReport=m.count;grantParity=InitialFromReport(m.seq);",
    )
    src = replace(
        src,
        "(prefix+(j+1)*610)*serviceUs",
        "(prefix+(j+1)*(602+grantParity))*serviceUs",
    )
    deadline = replace(
        deadline, "(8*n+599)/600", "(InitialFromReport(m.seq)*n+599)/600"
    )
    link = replace(link, "(n*8+599)/600", "(n*InitialFromReport(m.seq)+599)/600")
    # Log the limit actually signalled, after CoverageGrant.
    src = replace(
        src,
        "  action<<Now()<<','<<before<<','<<site<<','<<limitBefore<<','<<k<<','<<maskNow<<','<<maskNext<<','<<untilBlock[site]<<'\\n';",
        "",
    )
    src = replace(
        src,
        "       CoverageGrant(m,m.target,seq);",
        """       CoverageGrant(m,m.target,seq);
       action<<Now()<<','<<before<<','<<uint32_t(m.target)<<','<<limitBefore<<','<<((m.count>>18)&7)<<','<<maskNow<<','<<maskNext<<','<<untilBlock[m.target]<<'\\n';""",
    )
    deadline = replace(
        deadline,
        "     uint32_t take=std::min(ask,room-used);",
        """     if((mode&33554432)&&(m.count&(1u<<27))){
       NS_ABORT_MSG_IF(m.count&(1u<<21),"Mixed emergency repair");
       ask=std::min(byTime-used,5u*deficit+8u);
     }else if((mode&33554432)&&(m.count&(1u<<28))&&deficit<=96){
       NS_ABORT_MSG_IF(m.count&(1u<<21),"Mixed coded repair");
       ask=std::min(byTime-used,deficit+std::min(32u,3u+(deficit+1)/2));
     }
     uint32_t take=std::min(ask,room-used);""",
    )
    return src, link, deadline
