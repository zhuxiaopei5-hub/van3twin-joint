from pathlib import Path


def adapt(src, replace):
    src = replace(
        src,
        "Simulator::Schedule(MilliSeconds(2*n),&Experiment::Probe,this,n,m.seq);",
        "ClockProbe(n,m);",
    )
    code = (Path(__file__).parent / "admit.inc").read_text()
    src = replace(
        src,
        "void Admit(uint32_t k){",
        code
        + """
void Admit(uint32_t k,uint32_t prefix=0){
  if(mode&8192){OrderGrant(k,prefix);return;}""",
    )
    src = replace(src, "       Admit(k);", "       Admit(k,prefix);")
    src = replace(
        src,
        "     QueueFrame(n,m,earliest);",
        """     if(mode&8192)m.count=sourceId[base/sourceK];
     QueueFrame(n,m,earliest);""",
    )
    src = replace(
        src,
        "   ObserveDelivery(m);",
        """   if(mode&8192){
     if(m.count==1){
       m.count=2+(m.seq>>23);
       m.seq&=(1u<<23)-1;
     }
     auto &label=receivedId[m.last/sourceK];
     NS_ABORT_MSG_IF(m.count<2 || m.count>512 || (label && label!=m.count),"Source label mismatch");
     label=m.count;
   }
   ObserveDelivery(m);""",
    )
    return replace(
        src,
        "   decoded.insert(base);",
        """   if(mode&8192){
     m.count=receivedId[base/sourceK];
     NS_ABORT_MSG_IF(m.count<2,"Missing source at receiver");
   }
   decoded.insert(base);""",
    )
