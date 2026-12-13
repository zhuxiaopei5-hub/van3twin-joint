 // Causal OBU controller. Static transmitter coordinates and the two latest
 // vehicle fixes are the only geometry inputs. A poll only affects later ticks.
 std::string policy="rssi";
 uint32_t probeMode=0, proposal=2, atDeadline=0;
 bool adaptive=false;
 double fixTime=-1; Vector car,velocity;
 std::ofstream decisions;
 double Range(uint32_t n,double dt)const{
   Vector a=radio.all.Get(n)->GetObject<MobilityModel>()->GetPosition();
   double u=dt+Now()-fixTime;
   return CalculateDistance(Vector(car.x+velocity.x*u,car.y+velocity.y*u,car.z+velocity.z*u),a);
 }
 double Level(uint32_t n,double dt)const{
   return rssi[n]+20*std::log10(Range(n,lastProbe[n]-Now())/Range(n,dt));
 }
 double Horizon(uint32_t k)const{return .012+(sourceK*1.14+2)*k*serviceUs/1e6;}
 uint32_t Nearest(double dt,uint32_t omit=0)const{
   uint32_t b=0;
   for(uint32_t i=2;i<=6;++i)if(i!=omit&&(!b||Range(i,dt)<Range(b,dt)))b=i;
   return b;
 }
 uint32_t Demand(uint32_t seq,uint32_t best)const{
   if(probeMode==2)return (1u<<(seq%5))|(1u<<((seq+1)%5));
   const uint32_t a=Nearest(.35), b=Nearest(.85,a);
   uint32_t bits=1u<<(a-2);
   if(best&&best!=a)bits|=1u<<(best-2);
   else if(!best||Level(a,.85)<-55||Range(b,.85)<1.55*Range(a,.85))bits|=1u<<(b-2);
   return bits;
 }
 uint32_t Plan(uint32_t reference){
   if(policy=="rssi"&&!adaptive){proposal=windowChunks;return reference;}
   uint32_t site=0;double score=-1e8;
   for(uint32_t n=2;n<=6;++n){
     if(Now()-lastProbe[n]>=.35||rssi[n]<=-85||(policy=="rssi"&&reference!=n))continue;
     for(uint32_t k=1;k<=7;++k){
       if(adaptive?(k!=4&&k!=7):k!=windowChunks)continue;
       double h=Horizon(k), efficiency=k/std::ceil(h/.1);
       double end=Range(n,h);
       double risk=std::max(0.,-56-std::min(Level(n,0),Level(n,h)));
       double overshoot=std::max(0.,end-Range(Nearest(h),h)-1.0);
       double val=120*efficiency-.8*risk-.85*overshoot;
       if(policy=="predict")val+=-10*std::log10(Range(n,0)*end)+(preferredEdge==n?1.:0.);
       if(policy=="dist")val=-Range(n,0);
       if(val>score){site=n;proposal=k;score=val;}
     }
   }
   return site;
 }
