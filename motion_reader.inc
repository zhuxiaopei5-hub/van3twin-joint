 // The physics engine still replays SUMO positions. Only the optional control
 // estimator reads this stream, exactly once per report, in chronological order.
 std::string motionFile;
 std::ifstream motionIn;
 std::ofstream motionAudit;
 void UseEstimate(uint32_t tick){
   if(motionFile.empty())return;
   std::string row;
   NS_ABORT_MSG_IF(!std::getline(motionIn,row),"Missing estimate");
   auto fields=Split(row);
   NS_ABORT_MSG_IF(fields.size()!=7,"Malformed estimate");
   double a[7];
   for(int j=0;j<7;++j){
     a[j]=std::stod(fields[j]);
     NS_ABORT_MSG_IF(!std::isfinite(a[j]),"Non-finite motion estimate");
   }
   NS_ABORT_MSG_IF(std::abs(a[0]-Now())>1e-8 || a[1]>Now()+1e-8 || a[2]>a[1]+1e-8 ||
                   a[2]<=fixTime,"Stale, premature or nonmonotone estimate");
   fixTime=a[2];car=Vector(a[3],a[4],1.8);velocity=Vector(a[5],a[6],0);
   motionAudit<<tick<<','<<Now()<<','<<row<<'\n';
 }
