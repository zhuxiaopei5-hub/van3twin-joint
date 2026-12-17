from pathlib import Path


def adapt(src, replace):
    code = (Path(__file__).parent / "scheduler.inc").read_text()
    src = replace(
        src, " void OnPc5(Ptr<Socket>s)", code + "\n void OnPc5(Ptr<Socket>s)"
    )
    src = replace(
        src,
        "     if(!CanSend()||m.target<2||m.target>6||Now()<nextGrant)continue;",
        """     if(!CanSend()||m.target<2||m.target>6)continue;
     if(Now()<nextGrant){ReserveRefill(m);continue;}""",
    )
    src = replace(
        src,
        "     if(deadlineMode && repair){",
        "     if(DeferRepair(m,repair))continue;\n     if(deadlineMode && repair){",
    )
    return replace(
        src,
        "    k=NetLimit(site,k);",
        """    k=NetLimit(site,k);
    if((mode&256)&&site&&k==0&&LinkAge(site)<=.15&&rssi[site]>=-68.&&slope[site]>.25&&!Blocked(site)&&untilBlock[site]>.25)k=1;
    if((mode&2048)&&site&&LinkAge(site)<=.15&&streak[site]>=2&&
       !Blocked(site)&&untilBlock[site]>1.&&Now()-anchorTime>.4&&slope[site]>=-.3&&rssi[site]>=-65.)
       k=std::max(k,std::min(proposal,5u));
    if((mode&128)&&site&&k&&LinkAge(site)<=.15&&streak[site]>=2&&
       rssi[site]>=((mode&512)?-65.5:-63.)&&slope[site]>=-.6&&
       !Blocked(site)&&untilBlock[site]>.35&&Now()-anchorTime>.25)
      m.count|=((mode&1024)?(rssi[site]>=-63.?7u:3u):1u)<<24;""",
    )
