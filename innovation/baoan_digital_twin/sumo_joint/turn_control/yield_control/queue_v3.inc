if(yieldQueue){
    if(high){
      if(q==1 && std::abs(shortRise)<150. && longRise<350. && lag<7500.)
        budget=std::max(budget,8000.-lag);
    }else{
      budget=4400.+150.*(rateHat-4.)-lag+200.;
      if(shortRise< -350. && q==1 && lag+debt-periodMs<4550.)budget=3000.;
    }
  }
