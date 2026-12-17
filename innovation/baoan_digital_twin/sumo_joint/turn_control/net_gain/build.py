from pathlib import Path


def adapt(src, replace):
    code = (Path(__file__).parent / "net.inc").read_text()
    src = replace(
        src,
        "uint32_t SelectCommon(uint32_t current){",
        code + "\nuint32_t SelectCommon(uint32_t current){",
    )
    src = replace(
        src, "  before=current;", "  before=current;\n  if(mode&32)return NetSelect();"
    )
    src = replace(
        src,
        "  if(site && (mode&2)){",
        """  if(mode&32){
    k=NetLimit(site,k);
    m.count=(m.count&~(7u<<18))|(k<<18);
    // Allow repair and new data on one report if the chosen link is usable.
    if((mode&64)&&site&&k>=1&&LinkAge(site)<=.18&&rssi[site]>=-67.)m.count|=1u<<21;
  }else if(site && (mode&2)){""",
    )
    return src
