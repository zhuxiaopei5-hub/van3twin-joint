"""Embed frozen training tables in the ns-3 controller."""

from .capacity_model import tables


def extend(src, replace):
    rates, tails = tables()
    rate_cases = "\n".join(
        f"case {p * 100 + q * 16 + r * 2 + s}:return {rate};"
        for (p, q, r, s), rate in rates.items()
    )
    tail_cases = "\n".join(
        f"case {lag * 10 + left}:return {{{m},{g}}};"
        for (lag, left), (m, g) in tails.items()
    )
    key = "void OrderGrant(uint32_t k,uint32_t prefix){"
    helpers = """
std::array<double,10> pastGrantMs{};
double rateHat=4.;
double GrantRate(unsigned key)const{
  switch(key){
    RATE_CASES
    default:return 4.;
  }
}
std::pair<double,double> TailEstimate(unsigned key)const{
  switch(key){
    TAIL_CASES
    default:return {0.,0.};
  }
}
"""
    src = replace(
        src,
        key,
        helpers.replace("RATE_CASES", rate_cases).replace("TAIL_CASES", tail_cases)
        + key,
    )
    key = "const bool spare=periodMs>12.+610.*serviceUs/1000.;"
    src = replace(src, key, "const double capacityNominal=finish*1000.;\n    " + key)
    key = "    assigned[choice]=true;"
    return replace(
        src,
        key,
        """
    if(lossAware && (mode&16u)){
      const unsigned q=(queueReport>>29)&3u, refill=(queueReport>>24)&7u;
      const double t=Now()*1000.,left=appStop*1000.-t;
      double &prev=pastGrantMs[serial%10];
      if(!j){
        const bool slow=serial>=10 && t-prev>2100.;
        rateHat=GrantRate(periodMs*100+q*16+refill*2+slow);
      }
      prev=t;
      const double f=capacityNominal-9.95+(q==0 && refill==3 && j?300.:0.)
          -(refill==7 && spare?150.:0.)+(spare?0.:20.);
      const double debt=(serial+1-oldest)*periodMs;
      const double lag=f-firstMs-serial*periodMs;
      bool borrow=false,closing=false;
      if(!spare){
        const unsigned bin=std::clamp(int((lag-20.)/1000.),0,20)*10+
            std::clamp(int(left/5000.),0,9);
        const auto [margin,growth]=TailEstimate(bin);
        double cap=lag<3500.?margin:margin-.5*growth-500.;
        if(lag>7500. && left>20000.) cap-=300.;
        borrow=debt<=cap;
        closing=left<=4000. || left*rateHat<=70.*serial;
      }else{
        borrow=f-firstMs-oldest*periodMs<=4400.+150.*(rateHat-4.);
        closing=left*rateHat<=60.*serial;
      }
      choice=oldest;
      if((borrow || closing) && debt<=3000. && f<=appStop*1000.){
        for(uint32_t i=oldest;i<released;++i){
          if(!assigned[i] && f<=firstMs+i*periodMs+1000.){choice=i;break;}
        }
      }
    }
"""
        + key,
    )
