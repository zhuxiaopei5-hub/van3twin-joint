  if(rate==0.)return std::min(ask,64u);
  if(miss<=96 || rate>0.)return ask;
  return std::min(ask,miss+32);
