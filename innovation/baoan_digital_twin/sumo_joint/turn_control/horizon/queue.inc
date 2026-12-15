bool HorizonQueue()const{return (mode&(1u<<31)) && (mode&2u) && (mode&16u) && (mode&8u);}
bool NoEnd()const{return (mode&(1u<<31)) && (mode&2u) && (mode&16u) && (mode&65536u);}
// 120 s exceeds the slack bins and all radio guards; no knowledge of stop time.
double PolicySlack()const{return NoEnd()?120.:appStop-Now();}
std::array<double,40> lagHistory{};
int burstLeft=0, lastBurst=-51;
unsigned WindowOrder(unsigned j,unsigned k,unsigned released,double nominal){
  const unsigned q=(queueReport>>29)&3u, refill=(queueReport>>24)&7u;
  const bool high=periodMs==150;
  const double t=Now()*1000.;
  double &prev=pastGrantMs[j%10];
  if(!k)rateHat=GrantRate(periodMs*100+q*16+refill*2+(j>=10 && t-prev>2100.));
  prev=t;
  const double f=nominal-9.95+(q==0 && refill==3 && k?300.:0.)
           -(!high && refill==7?150.:0.)+(high?20.:0.);
  const double lag=f-firstMs-j*periodMs;
  const double shortRise=j>=15?lag-lagHistory[(j-15)%40]:0.;
  const double longRise=j>=40?lag-lagHistory[j%40]:0.;
  lagHistory[j%40]=lag;
  unsigned head=0;
  while(head<released && assigned[head])++head;
  NS_ABORT_MSG_IF(head>=released || head>j,"No released block");
  const double debt=(j+1-head)*periodMs;
  double budget=0.;
  if(high){
    budget=(lag<3500.?4800.:lag<6000.?7000.:lag<7500.?8350.:8450.)-lag;
    if(lag>9500. && q!=2 && shortRise<750. && longRise>700. && int(j)-lastBurst>50){
      lastBurst=j;
      burstLeft=20;
    }
    if(burstLeft>0){budget=3000.;--burstLeft;}
    if(lag>7500. && lag<9400. && std::abs(longRise)<60. && std::abs(shortRise)<100.)
      budget+=300.;
  }else{
    budget=4300.-lag+200.+100.*(rateHat-4.);
    if(lag>=3900. && q==0 && !refill && std::abs(shortRise)<600.)budget=3000.;
    if(lag>1800. && shortRise< -600.)budget+=400.;
  }
  if(debt<=budget && debt<=3000.){
    for(unsigned i=head;i<released;++i)
      if(!assigned[i] && f<=firstMs+i*periodMs+1000.)return i;
  }
  return head;
}
