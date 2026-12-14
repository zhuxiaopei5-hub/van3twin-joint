// Constant-rate producer at the RSU. A complete block becomes eligible at
// 3160 + n*periodMs milliseconds, regardless of the feedback or route.
uint32_t periodMs=0;
static constexpr int64_t firstMs=3160;
struct Bin {uint32_t source=0,repair=0,extra=0;};
std::map<uint32_t,Bin> bins;

void CheckStream()const{
  NS_ABORT_MSG_IF(!periodMs || appStop*1000<=firstMs || deadlineMode!=7,
                  "Expected periodic source and deadline-mode-7 feedback");
  int64_t length=std::llround(appStop*1000)-firstMs;
  NS_ABORT_MSG_IF(totalFrames!=sourceK*((length+periodMs-1)/periodMs),
                  "Duration does not match the stream");
}
uint32_t ReleasedFrames()const{
  int64_t elapsed=Simulator::Now().GetMilliSeconds()-firstMs;
  return elapsed<0?0:std::min(totalFrames,sourceK*uint32_t(1+elapsed/periodMs));
}
void CountRelease(const Message& m){
  auto& b=bins[Simulator::Now().GetMilliSeconds()/100];
  if(m.count==1)++b.repair;
  else if(m.kind==1)++b.source;
  else ++b.extra;
}
void WriteBins()const{
  std::ofstream f(output+"/service.csv");
  f<<"tick,source,repair,extra\n";
  for(const auto& [tick,b]:bins)
    f<<tick<<','<<b.source<<','<<b.repair<<','<<b.extra<<'\n';
}
