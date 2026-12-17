// At most the last sampled ego/lead kinematics feed these geometric flags.
// No path gains, future poses or route times are sent to the controller.
std::ifstream forecast;
std::string forecastFile;
uint32_t crossing=0;
void ApplyForecast(uint32_t &requests){
  if(forecastFile.empty())return;
  double observed;
  NS_ABORT_MSG_IF(!(forecast>>observed>>crossing)||observed>Now()||
                  Now()-observed>.101||crossing>31,"Invalid obstruction report");
  requests|=crossing;
}
void BoundForecast(Message &m){
  if(crossing){
    // Recheck within about 300 ms instead of committing to a long burst.
    uint32_t original=(m.count>>18)&7;
    m.count=(m.count&~(7u<<18))|(std::min(2u,original)<<18);
  }
}
