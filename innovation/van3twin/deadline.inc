 // Optional 32-byte deadline-aware protocol. OBU writes recommendations only.
 // Bits 1/2/4 independently enable batch repair, lean repair, bounded grants.
 uint32_t deadlineMode=0;

 uint32_t Deficit(uint32_t base)const{
   auto a=blockCount.find(base);
   auto p=parity.find(base);
   uint32_t have=(a==blockCount.end()?0:a->second)+(p==parity.end()?0:p->second.size());
   uint32_t need=End(base)-base;
   return need>have?need-have:0;
 }

 uint32_t LinkBlocks(uint32_t site)const{
   if(!site)return 0;
   // Re-evaluate after each grant. A weak reading permits one trial block.
   // Use only the last received measurement and two latest pose fixes.
   uint32_t limit=1;
   for(uint32_t k=1;k<=7;k++){
     double h=.012+k*610*serviceUs/1e6;
     if(Level(site,h)<-65.)break;
     limit=k;
   }
   return limit;
 }

 void EncodeBlocks(Message& m,uint32_t first){
   // last[0:6] is the earliest incomplete block, 127 denotes completion.
   // last[7:16,17:26] carries the two other deficits. count packs their
   // block indices and a three-bit link horizon. seq holds first deficit.
   m.last=first<totalFrames?first/sourceK:127;
   m.count=LinkBlocks(m.target)<<14;
   if(first>=totalFrames || !(deadlineMode&1))return;
   std::vector<std::pair<uint32_t,uint32_t>> more;
   for(uint32_t b=first+sourceK;b<totalFrames;b+=sourceK){
     uint32_t d=Deficit(b);
     if(d && d<End(b)-b)more.emplace_back(d,b/sourceK);
   }
   std::sort(more.begin(),more.end());
   for(size_t i=0;i<std::min<size_t>(2,more.size());i++){
     m.last|=more[i].first<<(7+10*i);
     m.count|=more[i].second<<(7*i);
   }
 }

 uint32_t RemainingPackets()const{
   return dataBudgetBytes?uint32_t((dataBudgetBytes-dataBytes)/2208):UINT32_MAX;
 }

 uint32_t GrantFit(const Message& m)const{
   uint32_t limit=(m.count>>14)&7;
   uint32_t room=RemainingPackets(), used=0, k=0;
   for(uint32_t base=issuedEnd;base<totalFrames && k<limit;base+=sourceK){
     uint32_t n=End(base)-base;
     uint32_t size=n+(8*n+599)/600+2;
     double t=.001+prepMs/1e3+(used+size)*serviceUs/1e6+.001+decodeMs/1e3;
     if(used+size>room || Now()+t>appStop)break;
     used+=size;
     ++k;
   }
   return k;
 }

 void RepairBatch(Message m){
   std::vector<std::pair<uint32_t,uint32_t>> requests;
   requests.emplace_back((m.seq>>3)&1023,(m.last&127)*sourceK);
   for(int i=0;i<2;i++){
     uint32_t deficit=(m.last>>(7+10*i))&1023;
     uint32_t base=((m.count>>(7*i))&127)*sourceK;
     if(deficit && base<issuedEnd)requests.emplace_back(deficit,base);
   }
   std::sort(requests.begin(),requests.end());
   uint32_t room=std::min(320u,RemainingPackets()),used=0;
   for(auto [deficit,base]:requests){
     NS_ABORT_MSG_IF(base>=issuedEnd || !deficit || deficit>End(base)-base,"Invalid repair feedback");
     double recovery=recoveryMs/1e3*(End(base)-base)/sourceK;
     double slack=appStop-Now()-.001-prepMs/1e3-.001-recovery;
     uint32_t byTime=uint32_t(std::max(0.,slack)*1e6/serviceUs);
     if((deadlineMode&4) && used+deficit>std::min(RemainingPackets(),byTime))continue;
     uint32_t ask=(deadlineMode&2)?deficit:(114*deficit+99)/100+2;
     uint32_t take=std::min(ask,room-used);
     if(!take)break;
     if(!used && activeEdge && activeEdge!=m.target){
       auto stop=m;stop.target=0;Command(activeEdge,stop);Log("HANDOVER",1,m);
     }
     activeEdge=m.target;
     auto repair=m;repair.kind=8;repair.last=base;repair.count=take;
     Command(activeEdge,repair);
     used+=take;
   }
   nextGrant=Now()+.02;
 }

 void QueueRepair(uint32_t n,const Message& m,double ready){
   NS_ABORT_MSG_IF(m.last%sourceK || m.last>=totalFrames || m.count>320,"Bad repair command");
   for(uint32_t j=0;j<m.count;++j){
     auto frame=New(6,n);
     frame.seq=82+(m.seq>>13)*320+j;
     frame.last=m.last;frame.dst=0;frame.target=1;frame.payload=2176;frame.count=1;
     ++counts["repair_frame_attempts"];QueueFrame(n,frame,ready);
   }
 }
