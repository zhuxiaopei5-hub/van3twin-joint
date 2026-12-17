// The application declares its deadline. No future channel or route inputs.
double lastCompletion=3.16;
bool Closing()const {
  return appStop-Now()<=3.;
}
bool RescueWindow()const {
  return Closing() || ((mode&8388608) && Now()-lastCompletion>=.45);
}
// Admit a stable, moderately weak neighbor only when the incumbent is
// deteriorating. Require a fresh measurement after the last obstruction.
bool Escape(uint32_t i)const {
  if(!(mode&2097152)||!RescueWindow()||!Usable(anchor)||i==anchor)return false;
  if(!Confirmed(i)||streak[i]<2||slope[i]<-.15||rssi[i]<-68.)return false;
  if(rssi[anchor]>-66.5||Now()-anchorTime<.4)return false;
  double lead=rssi[i]-rssi[anchor];
  return lead>=.45 || (slope[anchor]<-.15 && lead>=-.20);
}
void UrgentGrant(Message& m,uint32_t n,uint32_t &k)const {
  if(!RescueWindow()||!n)return;
  double slack=appStop-Now();
  double cost=.012+610*serviceUs/1e6+recoveryMs/1000.;
  if(Confirmed(n)&&rssi[n]>=-68. && slack>=cost && k==0)k=1;
  if(rssi[n]<-66.5||LinkAge(n)>.18||slack<2*cost){
    // A repair report cannot simultaneously open another weak block.
    m.count&=~((1u<<21)|(7u<<24));
    k=std::min(k,1u);
  }
  if(slack<cost && rssi[n]<-66.5)k=0;
  m.count=(m.count&~(7u<<18))|(k<<18);
}
