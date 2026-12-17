  if(rate==0.)return std::min(ask,64u);
  if(rate<0.)return std::min(ask,miss+32);
  // Use the last observed service fraction with a small safety margin.
  return std::min(ask,unsigned(std::ceil(1.1*miss/std::max(.24,rate)))+2);
