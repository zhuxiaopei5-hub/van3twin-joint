"""Adapt only the local stream build. The frozen single-object binaries are unchanged."""


def adapt(src, deadline, link, intent, replace):
    # Test storage of the in-turn loss latch across independent maneuvers.
    intent = replace(
        intent, "  if(!useTurn){", "  if(!useTurn){\n    if((variant>>18)&32)turnLoss=false;"
    )
    # Keep the aggregate PHY drop counter but omit the verbose PHY event log.
    src = replace(
        src,
        '++counts["wifi_phy_drops"];drops<<',
        '++counts["wifi_phy_drops"];if(brief)return;drops<<',
    )
    # Keep the existing 32-byte header, widen all three indices to 9 bits.
    # last: first index [0:8], other deficits [9:18,19:28].
    # count: other indices [0:8,9:17], horizon [18:20], active [21], risk [22:23].
    deadline = (
        deadline[: deadline.index("   // last[")] + deadline[deadline.index("   m.last=first") :]
    )
    for old, new in [
        ("sourceK:127", "sourceK:511"),
        ("<<18);", "<<22);"),
        ("<<14)", "<<18)"),
        ("1u<<17", "1u<<21"),
        (">>14", ">>18"),
        ("<<(7+10*i)", "<<(9+10*i)"),
        (">>(7+10*i)", ">>(9+10*i)"),
        ("<<(7*i)", "<<(9*i)"),
        (">>(7*i))&127", ">>(9*i))&511"),
        ("m.last&127", "m.last&511"),
        ("base<totalFrames && k<limit", "base<ReleasedFrames() && k<limit"),
    ]:
        deadline = replace(deadline, old, new)
    for old, new in [
        ("m.count>>18", "m.count>>22"),
        ("m.last&127", "m.last&511"),
        (">>(7+10*i)", ">>(9+10*i)"),
        (">>(7*i))&127", ">>(9*i))&511"),
        ("site=StableSite(site);", "if(variant&128)site=StableSite(site);"),
        ("  GuardGrant(site);", "  if(variant&128)GuardGrant(site);"),
    ]:
        link = replace(link, old, new)
    for old, new in [
        ("(m.last&127)==127", "(m.last&511)==511"),
        ("(m.last&127)*sourceK", "(m.last&511)*sourceK"),
        ("1u<<17", "1u<<21"),
        ("e.totalFrames>127*600", "e.totalFrames>511*600"),
        (
            'totalFrames%32,"Object frames must be multiple of 32"',
            'totalFrames%sourceK,"Expected whole stream blocks"',
        ),
        ("Synthetic object frames, multiple of 32", "Stream source frames, multiple of 600"),
        (
            "cmd.Parse(argc,argv);",
            'cmd.AddValue("periodMs","Block generation period in ms",e.periodMs);\n cmd.Parse(argc,argv);\n e.CheckStream();',
        ),
        ('#include "deadline.inc"', '#include "stream.inc"\n#include "deadline.inc"'),
        (
            '   if(m.count==1)++counts["repair_tx"];',
            '   CountRelease(m);\n   if(m.count==1)++counts["repair_tx"];',
        ),
        ("Simulator::Run();", "Simulator::Run();e.WriteBins();"),
    ]:
        src = replace(src, old, new)
    # All methods, including DIST/RSSI, log stream grants.
    i = src.index("  if(e.variant){\n   e.exitLog.open")
    j = src.index("   e.costLog.open", i)
    src = src[:i] + src[src.index("   e.exitLog.open", i) : j] + "  if(e.variant){\n" + src[j:]
    return src, deadline, link, intent


def add_bound(link, replace):
    # Separate binary for the diagnostic, preserving the 360-run study.
    link = replace(
        link,
        "std::ofstream exitLog;",
        """std::ofstream exitLog;
uint32_t heldSite=0, held=0;
double heldAt=-100.;""",
    )
    link = replace(
        link,
        "  if(risk){",
        """  if(flags&64){
    if(risk==3 && fit && !debt && !prefix){
      held=(m.target==heldSite && Now()-heldAt<=.15)?held+1:1;
      heldSite=m.target;
      heldAt=Now();
    }else held=0;
  }
  if(risk){""",
    )
    return replace(
        link,
        "if((flags&2)&&risk==3)limit=0;",
        """if((flags&2)&&risk==3){
      limit=0;
      // The same reserve and capacity tests below still apply.
      if((flags&64)&&held>=5){limit=1;held=0;}
    }""",
    )
