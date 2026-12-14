// Common information protocol. Capture a reference run, or replay the identical
// observations. On live validation, only the common polling schedule is retained.
std::string tapePath, cuePath;
std::ifstream tape,cues;
std::ofstream inputs,action;
uint32_t mode=0, maskNow=0, maskNext=0, requestMask=0;
bool live=false;
std::array<double,7> priorTime{}, priorPower{}, slope{}, clearedAt{};
std::array<uint32_t,7> streak{};
uint32_t before=0,limitBefore=0;
std::array<double,7> untilBlock{};
void ReadCommon(){
  double observed;
  uint32_t old=maskNow;
  NS_ABORT_MSG_IF(!(cues>>observed>>maskNow)||observed>Now()||Now()-observed>.101,"bad cue time");
  untilBlock.fill(10.);
  for(int j=1;j<=10;j++){
    NS_ABORT_MSG_IF(!(cues>>maskNext),"missing forecast sample");
    for(int i=2;i<=6;i++){
      auto bit=1u<<(i-2);
      if(!(maskNow&bit)&&(maskNext&bit))
        untilBlock[i]=std::min(untilBlock[i],observed+.1*j-Now());
    }
  }
  if(!tapePath.empty()){
    double tick;
    NS_ABORT_MSG_IF(!(tape>>tick>>requestMask)||std::abs(Now()-tick)>1e-7,"bad tape clock");
    for(int i=2;i<=6;i++){
      double t,p;
      NS_ABORT_MSG_IF(!(tape>>t>>p)||t>Now(),"future probe");
      if(!live){lastProbe[i]=t;rssi[i]=p;}
    }
  }
  for(int i=2;i<=6;i++){
    uint32_t bit=1u<<(i-2);
    if((old&bit)&&!(maskNow&bit))clearedAt[i]=observed;
    if(lastProbe[i]<=priorTime[i])continue;
    bool adjacent=lastProbe[i]-priorTime[i]<.25;
    slope[i]=adjacent?std::clamp(rssi[i]-priorPower[i],-2.,2.):0.;
    streak[i]=adjacent?streak[i]+1:1;
    priorTime[i]=lastProbe[i];priorPower[i]=rssi[i];
  }
}
uint32_t RecordCommon(uint32_t req){
  if(!tapePath.empty())req=requestMask;
  inputs<<Now()<<' '<<req;
  for(int i=2;i<=6;i++)inputs<<' '<<lastProbe[i]<<' '<<rssi[i];
  inputs<<'\n';
  return req;
}
// bits: 1 evidence-based choice, 2 adaptive burst, 4 dynamic geometry,
// 8 allow medium bursts on stable links.
bool Opening(uint32_t i)const{
  return (mode&4) && clearedAt[i]>0 && Now()-clearedAt[i]<1.2 && lastProbe[i]>clearedAt[i];
}
bool Blocked(uint32_t i)const{
  return (mode&4) && (maskNow&maskNext&(1u<<(i-2)));
}
uint32_t SelectCommon(uint32_t current){
  before=current;
  if(!(mode&1)||!current)return current;
  double best=-1e9;
  uint32_t site=current;
  for(uint32_t i=2;i<=6;i++){
    double age=Now()-lastProbe[i];
    if(age>=.35||rssi[i]<=-85)continue;
    double trend=std::clamp(Level(i,.70)-rssi[i],-1.,1.);
    double guard=(i==preferredEdge?.95:0.);
    double value=rssi[i]+trend+.4*slope[i]+guard-(age>.18?3.:0.);
    if(Blocked(i))value-=3;
    if((mode&4)&&untilBlock[i]<.65)value-=4;
    if(Opening(i)&&age<=.18&&rssi[i]>=-65. && (streak[i]>=2||(mode&16)))value+=2.;
    if(value>best){site=i;best=value;}
  }
  return site;
}
void ScheduleCommon(Message &m){
  uint32_t site=m.target;
  limitBefore=(m.count>>18)&7;
  uint32_t k=limitBefore;
  if(site && (mode&2)){
    double db=rssi[site],age=Now()-lastProbe[site];
    bool poor=age>.18||db< -67.5||Blocked(site);
    bool falling=(slope[site]<-.7||Level(site,.8)<db-.3);
    bool solid=streak[site]>=2 && db>=-66. && slope[site]>=-.5;
    if(poor)k=std::min(k,1u);
    else if(db< -64. && falling)k=std::min(k,3u);
    else if(db< -63.5 && streak[site]<2)k=std::min(k,3u);
    else if((mode&8)&&solid&&!useTurn&&k<3)k=3;
    // Bound only a grant crossing predicted onset on its own link.
    // Keep one block eligible even if no alternative was confirmed.
    if((mode&4) && untilBlock[site]<1.){
      const double timePerBlock=610*serviceUs/1e6;
      auto safe=uint32_t(std::max(1.,std::floor((untilBlock[site]-.05)/timePerBlock)));
      k=std::min(k,safe);
    }
    m.count=(m.count&~(7u<<18))|(k<<18);
  }
  action<<Now()<<','<<before<<','<<site<<','<<limitBefore<<','<<k<<','<<maskNow<<','<<maskNext<<','<<untilBlock[site]<<'\n';
}
