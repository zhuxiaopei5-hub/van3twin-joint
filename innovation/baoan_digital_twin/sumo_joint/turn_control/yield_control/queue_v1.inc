if(yieldQueue){
    // Project the cost of displacing the oldest block by one service slot.
    const double age=lag+debt-periodMs;
    if(high){
      const double cap=std::clamp(8500.-std::max(0.,longRise)*.5,4800.,8500.);
      budget=cap-lag;
      if(q==1 && std::abs(shortRise)<150. && age<8950.)budget=3000.;
    }else{
      budget=4400.+150.*(rateHat-4.)-lag+200.;
      if(shortRise< -350. && q==1 && age<4900.)budget=3000.;
    }
  }
