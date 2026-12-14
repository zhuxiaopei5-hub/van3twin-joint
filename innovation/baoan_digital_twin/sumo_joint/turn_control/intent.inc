// OBU inputs: timestamped radar estimates, past probes and static AP coordinates.
// No trajectory IDs, waypoint times or channel replay samples are visible here.
std::string intentFile;
std::ifstream intentIn;
std::ofstream turnLog;
uint32_t variant=0;
double pLeft=0,pRight=0,confidence=0,yawRate=0,approach=0;
uint32_t lead=0;
// Hold mode through the turn. Only OBU observations can arm this latch.
// Don't change the controller late in a transfer with <2 full grants left.
double activeUntil=-1;
bool useTurn=false;
std::array<double,7> memory{},stamp{};

double ArcRange(uint32_t n,double dt)const{
  Vector a=radio.all.Get(n)->GetObject<MobilityModel>()->GetPosition();
  double u=dt+Now()-fixTime,w=yawRate;
  if(std::abs(w)<1e-5)return Range(n,dt);
  double dx=std::sin(w*u)/w,dy=(1-std::cos(w*u))/w;
  return CalculateDistance(Vector(car.x+velocity.x*dx-velocity.y*dy,
                                  car.y+velocity.y*dx+velocity.x*dy,car.z),a);
}
void ReadIntent(){
  std::string row;
  NS_ABORT_MSG_IF(!std::getline(intentIn,row),"Missing intent");
  auto v=Split(row);
  NS_ABORT_MSG_IF(v.size()!=6,"Bad intent");
  double t=std::stod(v[0]),observed=std::stod(v[1]);
  NS_ABORT_MSG_IF(std::abs(t-Now())>1e-8||observed>Now()||Now()-observed>.021,"Wrong intent clock");
  pLeft=std::stod(v[2]);pRight=std::stod(v[3]);approach=std::stod(v[4]);
  yawRate=std::stod(v[5]);
  confidence=std::max(approach,std::min(1.,std::abs(pLeft-pRight)*2));
  if(!(variant&1)){confidence=0;yawRate=0;}
  lead=2;
  for(uint32_t n=2;n<=6;n++){
    if(ArcRange(n,1.3)<ArcRange(lead,1.3))lead=n;
    if(lastProbe[n]>stamp[n]){
      memory[n]=lastProbe[n]-stamp[n]>.35?rssi[n]:.65*memory[n]+.35*rssi[n];
      stamp[n]=lastProbe[n];
    }
  }
}
uint32_t TurnPlan(uint32_t reference){
  ReadIntent();
  if(variant&4){
    double direction=std::abs(pLeft-pRight);
    bool cue=approach>.4||direction>.30;
    if(cue && (Now()<activeUntil || unique+14*sourceK<=totalFrames))
      activeUntil=Now()+6.;
    useTurn=Now()<activeUntil;
    // Deceleration starts polling, but cannot determine the exit direction.
    // Do not favor a different serving AP on a braking cue alone.
    confidence=std::min(1.,2*direction);
  }else useTurn=true;
  if(!useTurn){
    uint32_t original=Plan(reference);
    LogTurn(reference,original);
    return original;
  }
  uint32_t site=0;
  double best=-1e9;
  for(uint32_t n=2;n<=6;n++){
    if(Now()-lastProbe[n]>=.35||rssi[n]<=-85)continue;
    double forecast=20*std::log10(Range(n,lastProbe[n]-Now())/ArcRange(n,1.05));
    double signal=.75*rssi[n]+.25*memory[n];
    double value=signal+(n==preferredEdge?2.5:0)+confidence*(forecast+(n==lead?.65:0));
    if(value>best){site=n;best=value;}
  }
  proposal=7;
  if(site){
    double endPower=rssi[site]+20*std::log10(Range(site,lastProbe[site]-Now())/ArcRange(site,1.05));
    if(confidence>.4 && (endPower<-65 || (lead!=site && endPower< -63)))proposal=3;
  }
  LogTurn(reference,site);
  return site;
}
void LogTurn(uint32_t reference,uint32_t site){
  turnLog<<Now()<<','<<pLeft<<','<<pRight<<','<<approach<<','<<yawRate<<','<<lead<<','<<reference<<','<<site<<','<<proposal<<','<<confidence<<','<<useTurn<<'\n';
}
uint32_t TurnPoll(uint32_t tick,uint32_t best)const{
  auto mask=Demand(tick,best);
  if(useTurn&&(confidence>.4||((variant&4)&&approach>.4))&&lead!=best&&best)mask=(1u<<(lead-2))|(1u<<(best-2));
  return mask;
}
uint32_t TurnLimit(uint32_t site)const{
  if(!useTurn)return LinkBlocks(site);
  if(!site)return 0;
  double power=rssi[site]+20*std::log10(Range(site,lastProbe[site]-Now())/ArcRange(site,.65));
  if(power < -69)return 1;
  return std::min(proposal,power < -65?3u:7u);
}
