"""Offline-only information interventions. Never compiled into the online controller."""


def instrument(src, replace):
    src = replace(
        src,
        " cmd.Parse(argc,argv);",
        """ cmd.AddValue("intervention","Offline diagnostics only",e.intervention);
 cmd.Parse(argc,argv);""",
    )
    src = replace(
        src,
        "struct Experiment {",
        r"""struct Experiment {
 uint32_t intervention=0;
 // Same downlink table and sample-and-hold rule as the simulator.
 double truth(uint32_t n,double lead) const {
   const auto &rows=table.links.at({0,int(n),0});
   const double t=std::min(appStop,Now()+lead);
   NS_ABORT_MSG_IF(rows.empty() || t>rows.back().time+1e-8,"missing oracle coverage");
   auto pos=std::upper_bound(rows.begin(),rows.end(),t+1e-10,
       [](double x, const ChannelSample& row){return x<row.time;});
   NS_ABORT_MSG_IF(pos==rows.begin(),"missing oracle history");
   return 20.+std::prev(pos)->gain-extra;
 }
 double oracleCost(uint32_t n) const {
   const int horizon=(intervention&4)?3:0;
   double loss=0;
   for(int j=0;j<=horizon;++j)
      loss+=600./(1.+std::exp((truth(n,.1*j)+69.)/1.55));
   return loss/(horizon+1);
 }
""",
    )
    src = replace(
        src,
        "  const double trend=rssi[n]+(predict?",
        "  const double trend=(intervention&1)?truth(n,.3):rssi[n]+(predict?",
    )
    src = replace(
        src,
        "    double outlook=db+3*fall;",
        "    double outlook=(intervention&1)?truth(n,.3):db+3*fall;",
    )
    src = replace(
        src,
        "    double cost=LossCost(i);",
        r"""    if(intervention&6){
      const double cost=oracleCost(i);
      if(cost<score || (cost==score && i==anchor)){score=cost;best=i;}
      continue;
    }
    double cost=LossCost(i);""",
    )
    return replace(
        src,
        "radio=BuildRadio(table,output);",
        r"""
 if(intervention==8){
    for(int n=2;n<=6;n++)
       for(auto &s:table.links.at({0,n,0}))s.gain=std::max(s.gain,-75.);
 }
 radio=BuildRadio(table,output);""",
    )
