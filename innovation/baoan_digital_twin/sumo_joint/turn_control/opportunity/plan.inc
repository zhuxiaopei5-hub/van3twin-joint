// Bit 0: receding-horizon site, bit 1: stop/continue repairs,
// bit 2: receding-horizon source scheduling, bit 3: constant service forecast.
uint32_t plan=0;

// OBU-side three-report path. Only candidates passing the original first-step
// checks can participate. No lookahead into the actual channel tape.
uint32_t SitePath(const std::vector<unsigned>& sites, const std::array<double,7>& initial)const {
  std::array<double,7> v{};
  for(int h=2;h>=1;--h){
    auto next=v;
    for(auto from:sites){
      v[from]=1e12;
      for(auto n:sites){
        const double db=rssi[n]+std::clamp(slope[n]*h,-1.6,.6);
        const double shortage=600./(1.+std::exp((db+69.)/1.55));
        const double risk=(Shadow(n) || untilBlock[n]<=.1*h) ? 140. : 0.;
        v[from]=std::min(v[from],(from==n?0.:115.)+shortage+risk+next[n]);
      }
    }
  }
  double best=1e12;
  unsigned chosen=0;
  for(auto n:sites){
    const double cost=initial[n]+v[n];
    if(cost<best){best=cost;chosen=n;}
  }
  return chosen;
}

struct Value { double reward; unsigned source; };
Value WindowValue(unsigned serial,double finish,double step,unsigned depth,
                  std::vector<unsigned>& waiting)const {
  if(waiting.empty() || !depth)return {0.,0};
  const unsigned head=waiting.front();
  unsigned live=head;
  for(auto x:waiting)if(finish<=firstMs+x*periodMs+1000.){live=x;break;}
  Value best{-1e30,head};
  for(int skip=0;skip<2;skip++){
    if(skip && (head==live || (serial+1-head)*periodMs>3000))continue;
    const unsigned x=skip?live:head;
    double benefit=finish<=firstMs+x*periodMs+1000.?1.:0.;
    const double age=std::max(0.,finish-firstMs-head*periodMs);
    const double tail=periodMs==150?9800.:5100.;
    if(skip)benefit-=std::pow(age/tail,4)*step/periodMs;
    auto pos=std::find(waiting.begin(),waiting.end(),x)-waiting.begin();
    waiting.erase(waiting.begin()+pos);
    benefit+=WindowValue(serial+1,finish+step,step,depth-1,waiting).reward;
    waiting.insert(waiting.begin()+pos,x);
    if(benefit>best.reward+1e-10)best={benefit,x};
  }
  return best;
}
std::vector<unsigned> Waiting(unsigned n)const{
  std::vector<unsigned> w;
  for(unsigned i=0;i<n;i++)if(!assigned[i])w.push_back(i);
  return w;
}
// Opportunity value of opening a new grant on this report. Mixed prefixes
// never exceed the actual reported debt and go through GrantFit and ExitLimit.
double NextValue(const Message &m,unsigned sent)const{
  if(!(m.count&(1u<<21)) || sent>=320 || !GrantFit(m,sent))return 0.;
  const unsigned serial=issuedEnd/sourceK;
  const unsigned q=(m.count>>29)&3, ref=(m.count>>24)&7;
  const bool slow=serial>=10 && Now()*1000.-pastGrantMs[serial%10]>2100.;
  const double rate=(plan&8)?4.:GrantRate(periodMs*100+q*16+ref*2+slow);
  const double f=Now()*1000.+12.+(sent+602+InitialFromReport(m.seq))*serviceUs/1000.
     +recoveryMs-9.95+(periodMs==150?20.:(ref==7?-150.:0.));
  auto w=Waiting(ReleasedFrames()/sourceK);
  return WindowValue(serial,f,1000./rate,3,w).reward;
}
// Exact stopping point on feasible nonempty prefixes of the protocol order.
// Scoring reads only the received PC5 feedback and local RSU history.
unsigned BestPrefix(const Message& m,const std::vector<std::pair<unsigned,unsigned>>& requests,
                    unsigned room)const{
  unsigned used=0, chosen=0;
  double total=0., best=-1e30;
  for(auto [miss,base]:requests){
    if(used==room)break;
    if(used+miss>RemainingPackets())continue;
    const auto take=std::min(RepairOffer(m,base,miss,used),room-used);
    const double rate=ReturnRate(base,miss,m.target);
    const double progress=std::min(1.,(rate<0.?1.:rate)*take/miss);
    used+=take;
    const bool timely=take>=miss && MarginMs(base,used)>=0.;
    total+=progress*((timely?1.:0.)+double(sourceK)/ (sourceK+miss));
    const double v=total-double(used)/320.+NextValue(m,used);
    if(v>best+1e-10){best=v;chosen=used;}
  }
  return chosen;
}
unsigned RepairOffer(const Message& m,unsigned base,unsigned miss,unsigned used)const{
  unsigned ask=miss;
  if(m.count&(1u<<27))ask=5*miss+8;
  else if((m.count&(1u<<28)) && miss<=96)ask+=std::min(32u,3u+(miss+1)/2);
  return (m.count&(1u<<21))?ask:Price(base,miss,ask,used,m.target);
}
