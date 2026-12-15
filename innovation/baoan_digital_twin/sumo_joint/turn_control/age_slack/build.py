"""Age-aware source selection on RSU-local state and the triggering report."""


def extend(src, replace):
    src = replace(
        src,
        "    if(mode&16384)finish+=recoveryMs/1000.;",
        """    if(mode&16384)finish+=recoveryMs/1000.;
    // Is the generation interval longer than a nominal prepared block?
    const bool spare=periodMs>12.+610.*serviceUs/1000.;
    if((mode&(1u<<30)) && spare && ((queueReport>>24)&7u)==7u)
      finish-=.150; // adjust the estimate only, never the decoder itself""",
    )
    return replace(
        src,
        "    if((mode&32768) && (serial-oldest+1)*periodMs>debtMs)choice=oldest;",
        """    if(mode&(1u<<28)){
      const double oldestAge=finish-(firstMs+oldest*periodMs)/1000.;
      const double remaining=appStop-Now();
      if(oldestAge<=4.5){
        debtMs=(mode&(1u<<29))?3000u:1500u;
      }else if(spare || remaining<=9.){
        debtMs=0;
      }else{
        const uint32_t budget=remaining>24.?10500u:8500u;
        const uint32_t work=(released-serial)*periodMs;
        debtMs=work<budget?std::min(1500u,(budget-work)/3u):0;
      }
    }
    if((mode&32768) && (serial-oldest+1)*periodMs>debtMs)choice=oldest;""",
    )
