"""Extend the RSU source queue without changing grants or radio signalling."""


def extend(src, replace):
    return replace(
        src,
        "    if((mode&32768) && (serial-oldest+1)*periodMs>1000)choice=oldest;",
        """    uint32_t debtMs=1000;
    if(mode&(1u<<26)){
      debtMs=1500;
      if(mode&(1u<<27)){
        // Pending work, measured in source periods, before this position.
        // Pay down outstanding displacement when the queue fills up.
        const uint32_t queuedMs=(released-serial)*periodMs;
        const uint32_t room=queuedMs<9000 ? (9000-queuedMs)/3 : 0;
        debtMs=std::clamp(room,periodMs,1500u);
      }
    }
    if((mode&32768) && (serial-oldest+1)*periodMs>debtMs)choice=oldest;""",
    )
