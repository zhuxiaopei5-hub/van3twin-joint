// Causal evidence from received probes only.
std::ofstream evidenceLog;
double LinkAge(uint32_t n)const{return Now()-lastProbe[n];}
double Margin(uint32_t n)const{return std::clamp(rssi[n]-memory[n],-2.,2.);}
uint32_t EvidencePlan(uint32_t reference){
  uint32_t strongest=0;
  for(uint32_t n=2;n<=6;n++){
    if(LinkAge(n)>.18||rssi[n]<=-85)continue;
    if(!strongest||rssi[n]>rssi[strongest])strongest=n;
  }
  double prior=confidence;
  if(variant&8){
    // A large turn probability does not imply that the nearest AP is reliable.
    double support=strongest?std::clamp(1.-(rssi[strongest]-rssi[lead])/2.,0.,1.):0.;
    if(LinkAge(lead)>.18)support=0;
    confidence*=support;
  }
  double best=-1e9;
  uint32_t site=0;
  for(uint32_t n=2;n<=6;n++){
    if(LinkAge(n)>=.35||rssi[n]<=-85)continue;
    double forecast=20*std::log10(Range(n,-LinkAge(n))/ArcRange(n,1.05));
    double score=.75*rssi[n]+.25*memory[n]+(n==preferredEdge?2.5:0)
                 +confidence*(forecast+(n==lead?.65:0));
    if((variant&8)&&strongest){
      double gap=rssi[strongest]-rssi[n];
      if(LinkAge(n)>.18 && gap> -2.)continue;
      if(gap>=2. && rssi[n]<-65 && Margin(strongest)>=0)continue;
      if(variant&32)score+=.65*Margin(n);
    }
    if(score>best){site=n;best=score;}
  }
  proposal=7;
  if(site){
    double endPower=rssi[site]+20*std::log10(Range(site,-LinkAge(site))/ArcRange(site,1.05));
    if(confidence>.4 && (endPower<-65 || (lead!=site && endPower< -63)))proposal=3;
    if(variant&16){
      double change=Margin(site);
      if(change<-.65 && rssi[site]<-64)proposal=3;
      if(change<-.85 && rssi[site]<-65)proposal=1;
      if(LinkAge(site)>.18)proposal=1;
      if((variant&64) && (rssi[site]<-68.5 || (LinkAge(site)>.18&&rssi[site]<-67)))site=0;
    }
  }
  evidenceLog<<Now()<<','<<prior<<','<<confidence<<','<<lead<<','<<strongest<<','<<site<<','<<proposal;
  for(uint32_t n=2;n<=6;n++)evidenceLog<<','<<lastProbe[n]<<','<<rssi[n]<<','<<memory[n];
  evidenceLog<<'\n';
  LogTurn(reference,site);
  return site;
}
