"""Deadline opportunity control on the RSU. Bit 1 is idle under NetSelect."""


def extend(src, replace):
    src = replace(
        src,
        "    uint32_t oldest=released, choice=released;",
        r"""
    const bool lossAware=(mode&(1u<<31)) && (mode&2u);
    // A later block in a medium refill without fast confirmation often
    // needs two more recovery opportunities. Do not queue a rescue blindly.
    if(lossAware && j>0 && ((queueReport>>24)&7u)==3u && ((queueReport>>29)&3u)==0u)
      finish+=.340;
    uint32_t oldest=released, choice=released;""",
    )
    return replace(
        src,
        "    if((mode&32768) && (serial-oldest+1)*periodMs>debtMs)choice=oldest;",
        r"""
    if(lossAware){
      const double left=appStop-Now();
      const double due=std::min(appStop,(firstMs+choice*periodMs+1000)/1000.);
      const double cost=(602+grantParity)*serviceUs/1e6+.012;
      // One opportunity is at risk only if FIFO would miss the deadline,
      // service now would meet it, and the next nominal position would not.
      const bool loss=choice!=oldest && finish<=due && finish+cost>due;
      const double headAge=finish-(firstMs+oldest*periodMs)/1000.;
      if(!spare && left>2. && headAge>8.5)debtMs=0;
      if(!spare && left<=2. && loss)debtMs=std::max(debtMs,1200u);
      if(finish>appStop)choice=oldest;
    }
    if((mode&32768) && (serial-oldest+1)*periodMs>debtMs)choice=oldest;""",
    )
