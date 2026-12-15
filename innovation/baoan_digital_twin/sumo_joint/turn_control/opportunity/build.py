"""Inject the planner only into the separate decision executable."""

from pathlib import Path


def extend(src, deadline, replace):
    src = replace(
        src,
        " cmd.Parse(argc,argv);",
        ' cmd.AddValue("plan","Finite horizon controller flags",e.plan);\n cmd.Parse(argc,argv);',
    )
    key = "bool HorizonQueue()"
    src = replace(
        src, key, Path(__file__).with_name("plan.inc").read_text() + "\n" + key
    )
    key = "  const double lag=f-firstMs-j*periodMs;"
    src = replace(
        src,
        key,
        """  if(plan&4){
    auto w=Waiting(released);
    NS_ABORT_MSG_IF(w.empty(),"Empty released queue");
    return WindowValue(j,f,1000./((plan&8)?4.:rateHat),3,w).source;
  }
"""
        + key,
    )
    key = "uint32_t NetSelect(){"
    src = replace(
        src,
        key,
        key
        + """
  std::vector<unsigned> sites;
  std::array<double,7> initial{};""",
    )
    key = "    if(cost<score){score=cost;best=i;}"
    src = replace(
        src, key, "    if(plan&1){sites.push_back(i);initial[i]=cost;}\n" + key
    )
    key = "  if(best && best!=anchor)"
    src = replace(src, key, "  if(plan&1)best=SitePath(sites,initial);\n" + key)
    key = "   uint32_t room=std::min(320u,RemainingPackets()),used=0;"
    deadline = replace(
        deadline,
        key,
        key
        + """
   if((plan&2) && requests.size()>1){
     NS_ABORT_MSG_IF(!yieldRepair || deadlineMode!=7,"Unexpected repair mode");
     room=BestPrefix(m,requests,room);
   }""",
    )
    return src, deadline
