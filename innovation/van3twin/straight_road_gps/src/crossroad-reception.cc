// GPS-gated road probes. Packet metadata reused from the isolated straight-road baseline.
#include "radio-topology.h"
#include <filesystem>
#include <deque>
#include "calibration.h"
#include <tuple>
#include <limits>
using namespace ns3;
using namespace reception;
namespace {
constexpr uint16_t WIFI_PROTOCOL=0x88b5,PC5_PORT=41000,RELAY_PORT=40400;
struct Message : Header {
  uint8_t kind=0,src=0,dst=255,target=0;uint32_t seq=0,count=0,last=0,payload=0;uint64_t sent=0;
  static TypeId GetTypeId(){static TypeId tid=TypeId("reception::Message").SetParent<Header>().AddConstructor<Message>();return tid;}
  TypeId GetInstanceTypeId()const override{return GetTypeId();}
  uint32_t GetSerializedSize()const override{return 32;}
  void Serialize(Buffer::Iterator i)const override {
    i.WriteHtonU32(0x52435031);i.WriteU8(kind);i.WriteU8(src);i.WriteU8(dst);i.WriteU8(target);
    i.WriteHtonU32(seq);i.WriteHtonU32(sent>>32);i.WriteHtonU32(sent&0xffffffff);i.WriteHtonU32(count);i.WriteHtonU32(last);i.WriteHtonU32(payload);
  }
  uint32_t Deserialize(Buffer::Iterator i)override {
    NS_ABORT_MSG_IF(i.ReadNtohU32()!=0x52435031,"Invalid reception header");kind=i.ReadU8();src=i.ReadU8();dst=i.ReadU8();target=i.ReadU8();
    seq=i.ReadNtohU32();sent=uint64_t(i.ReadNtohU32())<<32;sent|=i.ReadNtohU32();count=i.ReadNtohU32();last=i.ReadNtohU32();payload=i.ReadNtohU32();return 32;
  }
  void Print(std::ostream&o)const override{o<<unsigned(kind)<<':'<<unsigned(src)<<':'<<seq;}
};
// Observer metadata, not transmitted bytes and never consulted for reception decisions.
struct ObserverTag : Tag {
  uint8_t src=0,kind=0;uint32_t seq=0;
  static TypeId GetTypeId(){static TypeId tid=TypeId("reception::ObserverTag").SetParent<Tag>().AddConstructor<ObserverTag>();return tid;}
  TypeId GetInstanceTypeId()const override{return GetTypeId();}
  uint32_t GetSerializedSize()const override{return 6;}
  void Serialize(TagBuffer b)const override{b.WriteU8(src);b.WriteU8(kind);b.WriteU32(seq);}
  void Deserialize(TagBuffer b)override{src=b.ReadU8();kind=b.ReadU8();seq=b.ReadU32();}
  void Print(std::ostream&o)const override{o<<unsigned(src)<<':'<<seq;}
};

// Physical node 0 is the OBU, 1 the coordinator and 2..6 are WiFi 1..5.
// Only positions actually received on PC5 enter the coordinator's state.
struct Experiment {
  RadioSetup radio;
  ReplayTable table;
  std::string input,output,stations;
  std::array<double,5> road{};
  std::array<Ptr<Socket>,7> wifi{},wireTx{},wireRx{};
  std::array<Ptr<Socket>,2> pc5{};
  std::array<int64_t,7> until{};
  std::array<uint32_t,7> grant{},serial{},sourceCmd{};
  std::map<const Socket*,uint32_t> socketNodes;
  std::ofstream positions,control,probes,rx;
  int64_t lastRx=-1;
  uint32_t xMm=0,selected=0,pcSeq=0,gateSeq=0,posSeq=0;
  bool valid=false,active=false;
  static constexpr int64_t stopNs=23000000000LL;
  static int64_t Now(){return Simulator::Now().GetNanoSeconds();}
  Ptr<Packet> Pack(const Message&m){
    auto p=Create<Packet>(m.payload);p->AddHeader(m);
    ObserverTag t;t.src=m.src;t.kind=m.kind;t.seq=m.seq;p->AddPacketTag(t);return p;
  }
  void Log(const char* event,const Message&m,uint32_t edge=0){
    control<<Now()<<','<<event<<','<<m.seq<<','<<edge<<','<<unsigned(m.target)
           <<','<<m.count<<','<<m.last<<','<<m.sent<<'\n';
  }
  void SetPose(uint32_t node,Vector point,bool present){
    auto model=radio.all.Get(node)->GetObject<MobilityModel>();
    model->SetPosition(point);
    if(node==0){
      active=present;
      positions<<Now()<<','<<active<<','<<model->GetPosition().x<<','<<point.y<<'\n';
    }
  }
  void LoadMobility(){
    std::ifstream stream(input+"/mobility.csv");std::string line;
    NS_ABORT_MSG_IF(!stream,"missing mobility");
    std::getline(stream,line);
    while(std::getline(stream,line)){
      auto v=Split(line);
      Simulator::Schedule(Seconds(std::stod(v[0])),&Experiment::SetPose,this,
         uint32_t(std::stoul(v[1])),Vector(std::stod(v[4]),std::stod(v[5]),std::stod(v[6])),v[3]=="1");
    }
  }
  // Project SUMO vehicle centre onto the five stations, not onto a fitted time axis.
  double RoadX(){
    double x=radio.all.Get(0)->GetObject<MobilityModel>()->GetPosition().x;
    double u=std::clamp(x/15.,0.,4.);
    int i=std::min(3,int(u));
    return road[i]+(u-i)*(road[i+1]-road[i]);
  }
  void Position(){
    if(Now()>=stopNs)return;
    Message m;m.kind=3;m.src=0;m.dst=1;m.payload=12;m.seq=pcSeq++;
    m.sent=Now();m.count=std::lround(1000*RoadX());m.last=active;
    NS_ABORT_MSG_IF(pc5[0]->SendTo(Pack(m),0,InetSocketAddress(radio.pc5Group,PC5_PORT))!=44,"position");
    Log("POS_TX",m);
    Simulator::Schedule(MilliSeconds(200),&Experiment::Position,this);
  }
  void OnPc5(Ptr<Socket>s){
    while(auto p=s->Recv()){
      Message m;p->RemoveHeader(m);
      if(m.kind!=3||m.src!=0||s!=pc5[1])continue;
      if(lastRx>=0&&m.seq<=posSeq){Log("POS_DUP",m);continue;}
      lastRx=Now();xMm=m.count;valid=m.last;posSeq=m.seq;
      Log("POS_RX",m);
    }
  }
  double Boundary(int i){return (road.at(i)+road.at(i+1))/2;}
  uint32_t Select(){
    if(!valid||lastRx<0||Now()-lastRx>1500000000LL)return 0;
    double x=xMm/1000.;
    if(selected){
      double lo=selected==1 ? 0 : Boundary(selected-2);
      double hi=selected==5 ? road.back() : Boundary(selected-1);
      if(x>=lo-2.0 && x<=hi+2.0)return selected;
    }
    if(x<0||x>road.back())return 0;
    for(int i=0;i<4;i++)if(x<=Boundary(i))return i+1;
    return 5;
  }
  void Gate(){
    if(Now()>=stopNs)return;
    selected=Select();
    Message m;m.kind=5;m.src=1;m.seq=gateSeq++;m.count=xMm;m.last=posSeq;
    m.target=selected;m.sent=Now();Log("GATE",m);
    for(uint32_t n=2;n<=6;n++){
      m.dst=n;
      NS_ABORT_MSG_IF(wireTx[n]->SendTo(Pack(m),0,InetSocketAddress(radio.wireEdge[n],RELAY_PORT))!=32,"gate");
    }
    Simulator::Schedule(MilliSeconds(100),&Experiment::Gate,this);
  }
  void OnWire(Ptr<Socket>s){
    auto n=socketNodes.at(PeekPointer(s));
    while(auto p=s->Recv()){
      Message m;p->RemoveHeader(m);
      NS_ABORT_MSG_IF(m.dst!=n||m.kind!=5,"gate destination");
      Log("WIRE_RX",m,n-1);
      until[n]=Now()+500000000LL;grant[n]=m.target;sourceCmd[n]=m.seq;
    }
  }
  // Check authorization at each submission. Inactive sender polls each 5 ms.
  // Keep the baseline calibrated NIC service time, with no added inter-frame gap.
  void Pump(uint32_t n){
    if(Now()>=stopNs-1000000)return;
    if(grant[n]!=n-1||Now()>until[n]){
      Simulator::Schedule(MilliSeconds(5),&Experiment::Pump,this,n);return;
    }
    Message m;m.kind=4;m.src=n;m.dst=0;m.sent=Now();m.seq=serial[n]++;
    m.payload=2176-m.GetSerializedSize();m.last=sourceCmd[n];
    PacketSocketAddress dest;
    dest.SetSingleDevice(radio.wifiDevices.Get(n-1)->GetIfIndex());
    dest.SetPhysicalAddress(Mac48Address::GetBroadcast());dest.SetProtocol(WIFI_PROTOCOL);
    NS_ABORT_MSG_IF(wifi[n]->SendTo(Pack(m),0,dest)!=2176,"probe");
    probes<<Now()<<",SUBMIT,"<<n-1<<','<<m.seq<<','<<m.last<<'\n';
    Simulator::Schedule(NanoSeconds(std::llround(serviceUs*1000)),&Experiment::Pump,this,n);
  }
  void OnWifi(Ptr<Socket>s){
    while(auto p=s->Recv()){
      Message m;p->RemoveHeader(m);
      NS_ABORT_MSG_IF(m.kind!=4||m.GetSerializedSize()+p->GetSize()!=2176,"malformed probe");
      probes<<Now()<<",APP_RX,"<<unsigned(m.src-1)<<','<<m.seq<<','<<m.last<<'\n';
    }
  }
  static void CheckVector(uint16_t f,WifiTxVector tv,uint16_t sta){
    NS_ABORT_MSG_IF(f!=5290||tv.GetChannelWidth()!=80||tv.GetNss(sta)!=1||
      tv.GetMode(sta).GetUniqueName()!="HeMcs7"||tv.GetGuardInterval()!=800,"unexpected HE vector");
  }
  void Tx(Ptr<const Packet>p,uint16_t f,WifiTxVector tv,MpduInfo,uint16_t sta){
    ObserverTag tag;WifiMacHeader header;
    auto copy=p->Copy();
    // ns-3 may wrap a single HE MPDU in a delimiter.
    if(tv.IsAggregation()){AmpduSubframeHeader delim;copy->RemoveHeader(delim);}
    copy->PeekHeader(header);
    NS_ABORT_MSG_IF(!p->PeekPacketTag(tag)||tag.kind!=4||!header.GetAddr1().IsBroadcast(),"unexpected TX "<<unsigned(tag.kind)<<" "<<header.GetAddr1()<<" "<<p->GetSize());
    CheckVector(f,tv,sta);
    probes<<Now()<<",PHY_TX,"<<unsigned(tag.src-1)<<','<<tag.seq<<",\n";
  }
  void Rx(Ptr<const Packet>p,uint16_t f,WifiTxVector tv,MpduInfo,SignalNoiseDbm sn,uint16_t sta){
    ObserverTag tag;
    NS_ABORT_MSG_IF(!p->PeekPacketTag(tag)||tag.kind!=4,"unexpected RX");
    CheckVector(f,tv,sta);
    rx<<Now()<<','<<unsigned(tag.src-1)<<','<<tag.seq<<','<<sn.signal<<','<<sn.noise<<','<<p->GetSize()<<'\n';
  }
  void Setup(){
    std::ifstream st(stations);
    for(auto &v:road){st>>v;NS_ABORT_MSG_IF(!st,"missing stations");}
    NS_ABORT_MSG_IF(!std::filesystem::create_directories(output),"choose a fresh output path");
    auto open=[&](std::ofstream&s,std::string name,std::string header){
      s.open(output+"/"+name);NS_ABORT_MSG_IF(!s,"output");s<<std::setprecision(13)<<header<<'\n';
    };
    open(positions,"vehicle.csv","t_ns,active,x_m,y_m");
    open(control,"control.csv","t_ns,event,seq,wifi,selected,road_mm,valid_or_pos_seq,sent_ns");
    open(probes,"probes.csv","t_ns,event,wifi,seq,gate_seq");
    open(rx,"vehicle_rx.csv","rx_ns,wifi,seq,signal_dbm,noise_dbm,phy_bytes");
    table.Load(input+"/channels.csv",output+"/channel-applied.csv",0);
    radio=BuildRadio(table,output);LoadMobility();
    for(uint32_t i=0;i<6;i++){
      uint32_t n=i?i+1:0;
      auto device=radio.wifiDevices.Get(i);
      wifi[n]=Socket::CreateSocket(radio.all.Get(n),PacketSocketFactory::GetTypeId());
      PacketSocketAddress addr;addr.SetSingleDevice(device->GetIfIndex());addr.SetProtocol(WIFI_PROTOCOL);
      NS_ABORT_MSG_IF(wifi[n]->Bind(addr)<0,"WiFi bind");
      auto phy=DynamicCast<WifiNetDevice>(device)->GetPhy();
      if(n==0){
        wifi[n]->SetRecvCallback(MakeCallback(&Experiment::OnWifi,this));
        phy->TraceConnectWithoutContext("MonitorSnifferRx",MakeCallback(&Experiment::Rx,this));
      }else{
        phy->TraceConnectWithoutContext("MonitorSnifferTx",MakeCallback(&Experiment::Tx,this));
        Simulator::ScheduleNow(&Experiment::Pump,this,n);
      }
    }
    for(uint32_t n=0;n<2;n++)pc5[n]=CreatePc5Socket(radio.all.Get(n),radio.pc5Devices.Get(n),PC5_PORT);
    pc5[1]->SetRecvCallback(MakeCallback(&Experiment::OnPc5,this));
    for(uint32_t n=2;n<=6;n++){
      wireTx[n]=Socket::CreateSocket(radio.pc5Rsu,UdpSocketFactory::GetTypeId());
      wireRx[n]=Socket::CreateSocket(radio.all.Get(n),UdpSocketFactory::GetTypeId());
      NS_ABORT_MSG_IF(wireTx[n]->Bind(InetSocketAddress(radio.wireRsu[n],RELAY_PORT))<0,"TX bind");
      NS_ABORT_MSG_IF(wireRx[n]->Bind(InetSocketAddress(radio.wireEdge[n],RELAY_PORT))<0,"RX bind");
      socketNodes[PeekPointer(wireRx[n])]=n;
      wireRx[n]->SetRecvCallback(MakeCallback(&Experiment::OnWire,this));
    }
    Simulator::Schedule(MilliSeconds(200),&Experiment::Position,this);
    Simulator::Schedule(MilliSeconds(100),&Experiment::Gate,this);
  }
};
}
int main(int argc,char**argv){
  Experiment e;CommandLine cmd;
  cmd.AddValue("input","SUMO + Sionna inputs",e.input);
  cmd.AddValue("output","Fresh output folder",e.output);
  cmd.AddValue("stations","Road stations in metres",e.stations);
  cmd.Parse(argc,argv);RngSeedManager::SetSeed(1);RngSeedManager::SetRun(1);
  e.Setup();Simulator::Stop(Seconds(24));Simulator::Run();Simulator::Destroy();
  std::cout<<"GPS road run completed."<<std::endl;
}
