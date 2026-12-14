// Limit only after observing loss during a turn, on a non-improving link.
// The optional latch retains that evidence through the active transfer.
bool turnLoss=false;
void GuardGrant(uint32_t site){
  if(!site || !Pressured() || site!=serving || samples<80 ||
     Now()-servedAt>=.50 || loss<=.02)return;
  if(std::abs(yawRate)>.15 && Margin(site)<=0){
    turnLoss=true;
    proposal=1;
  }else if((variant&131072) && turnLoss)proposal=1;
}
