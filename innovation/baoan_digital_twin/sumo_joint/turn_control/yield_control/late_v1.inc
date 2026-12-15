  if(rate>=0. && rate<.08)return std::min(ask,64u);
  if(rate<0.)return std::min(ask,miss+std::min(32u,(miss+1)/2));
  return std::min(ask,unsigned(std::ceil(miss/std::max(.40,rate)))+2);
