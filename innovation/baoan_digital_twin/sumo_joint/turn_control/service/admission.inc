// RSU source admission, before transport numbering. A block can be
// superseded only while queued. Once admitted, all repairs keep its ID.
bool wideScan=false;
uint32_t maxWaitMs=0, skipped=0;
std::ofstream admission;
void Admit(uint32_t k){
  uint32_t first=issuedEnd/sourceK+skipped;
  const uint32_t released=ReleasedFrames()/sourceK;
  NS_ABORT_MSG_IF(first+k>released,"Admission before generation");
  // Preserve the feasible grant size. Only replace stale unassigned blocks
  // when equally many fresh blocks have already arrived.
  while(maxWaitMs && first+k<released &&
        Simulator::Now().GetMilliSeconds() > firstMs+first*periodMs+maxWaitMs){
    ++first;++skipped;
  }
  for(uint32_t j=0;j<k;++j)
    admission<<Now()<<','<<issuedEnd/sourceK+j<<','<<first+j<<','<<released<<'\n';
}
