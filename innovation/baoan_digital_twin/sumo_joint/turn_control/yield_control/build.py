"""Apply the joint scheduler on top of the frozen no-endpoint radio."""

from pathlib import Path


def extend(src, deadline, replace, version):
    # Unpack only for the no-endpoint branch, before the old policy reads mode.
    src = replace(
        src,
        " cmd.Parse(argc,argv);",
        """ cmd.Parse(argc,argv);
 if(e.NoEnd() && e.HorizonQueue()){
   e.yieldRepair=e.mode&262144u;
   e.yieldQueue=e.mode&1u;
   e.mode&=~(262144u|1u);
 }""",
    )
    key = "bool HorizonQueue()"

    def fragment(name):
        return Path(__file__).with_name(name + ".inc").read_text()

    small = {
        1: "(miss<=96 && ReturnRate(base,miss,m.target)>=.25)",
        2: "miss<=96",
        3: "(miss<=96 && ReturnRate(base,miss,m.target)!=0.)",
    }[version]
    policy = replace(fragment("repair"), "@SMALL@", small)
    policy = replace(policy, "@LATE@", fragment(f"late_v{version}").rstrip())
    src = replace(src, key, policy + "\n" + key)
    src = replace(
        src,
        "if(waitRepair<0.)waitRepair=Now();",
        """if(yieldRepair && Immediate(m)){waitRepair=-1.;return false;}
  if(waitRepair<0.)waitRepair=Now();""",
    )
    key = "if(debt<=budget && debt<=3000.)"
    src = replace(src, key, fragment(f"queue_v{version}") + "  " + key)
    key = "std::sort(requests.begin(),requests.end());"
    deadline = replace(
        deadline,
        key,
        key
        + """
   if(yieldRepair){
     std::stable_partition(requests.begin(),requests.end(),[&](const auto& req){
       return req.first<=320 && MarginMs(req.second,req.first)>=0.;
     });
   }""",
    )
    key = "uint32_t take=std::min(ask,room-used);"
    deadline = replace(
        deadline,
        key,
        """if(yieldRepair && !(m.count&(1u<<21)))
       ask=Price(base,deficit,ask,used,m.target);
     """
        + key,
    )
    key = "Command(activeEdge,repair);"
    deadline = replace(
        deadline,
        key,
        """if(yieldRepair)historyRepair[base/sourceK]={deficit,take,m.target,Now()};
     """
        + key,
    )
    if version == 3:
        # Enforce physical shutdown at dispatch, without passing a countdown
        # to the policy. A timer armed before shutdown may fire afterwards.
        src = replace(
            src,
            "void TryRefill(Message m){",
            "void TryRefill(Message m){\n  if(Now()>=appStop)return;",
        )
        src = replace(
            src,
            "if(!CanSend()||m.target<2",
            "if(Now()>=appStop||!CanSend()||m.target<2",
        )
    return src, deadline
