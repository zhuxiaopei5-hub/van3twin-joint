if(yieldQueue && !high){
    // Project the cost of displacing the oldest block by one service slot.
    const double age=lag+debt-periodMs;
    budget=4400.+150.*(rateHat-4.)-lag+200.;
    if(shortRise< -350. && q==1 && age<4550.)budget=3000.;
  }
  if(yieldQueue && high){
    // Protect old work from extended bursts; allow short rescues on a
    // recently steady link, even when the service horizon is unknown.
    if(lag<7000.)budget=7000.-lag;
    if(lag>=7000. && lag<9500.){
      budget=8350.-lag;
      if(q==1 && std::abs(shortRise)<100. && std::abs(longRise)<200.)
        budget=8750.-lag;
    }
    if(lag>=9500. && lag+debt>12750.)budget=0.;
  }
