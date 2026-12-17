"""Generate the endpoint-independent queue and a separate radio intervention."""

from pathlib import Path


def extend(src, deadline, link, replace, revision):
    # The flag used for LimitAdvance is free for this controller family.
    src = replace(
        src,
        "if(mode&65536)choice=LimitAdvance",
        "if((mode&65536) && !NoEnd())choice=LimitAdvance",
    )
    key = "void OrderGrant(uint32_t k,uint32_t prefix){"
    src = replace(
        src, key, (Path(__file__).with_name("queue.inc")).read_text() + "\n" + key
    )
    key = "    const bool spare=periodMs>12.+610.*serviceUs/1000.;"
    start = src.index("void OrderGrant(")
    src = src[:start] + replace(
        src[start:],
        key,
        """    if(HorizonQueue()){
      const unsigned serial=issuedEnd/sourceK+j;
      const unsigned choice=WindowOrder(serial,j,released,capacityNominal);
      assigned[choice]=true;
      sourceId[serial]=choice+2;
      admission<<Now()<<','<<serial<<','<<choice<<','<<released<<'\\n';
      continue;
    }
"""
        + key,
    )
    # Same hard experiment termination. No look-ahead to that time in the
    # radio policy, resource fitting or the ablated capacity controller.
    cut = src.index("void OrderGrant(")
    rest = src[cut:]
    rest = rest.replace("appStop-Now()", "PolicySlack()")
    rest = rest.replace("appStop*1000.-t", "PolicySlack()*1000.")
    rest = rest.replace("f<=appStop*1000.", "(NoEnd() || f<=appStop*1000.)")
    rest = rest.replace("std::min(appStop,", "std::min(Now()+PolicySlack(),")
    rest = rest.replace("if(finish>appStop)", "if(!NoEnd() && finish>appStop)")
    src = src[:cut] + rest
    deadline = replace(deadline, "Now()+t>appStop", "(!NoEnd() && Now()+t>appStop)")
    deadline = replace(deadline, "appStop-Now()", "PolicySlack()")
    link = replace(link, "appStop-Now()", "PolicySlack()")
    if revision == 2:
        # Restore a repair burst on an isolated weak link after a measured stall.
        src = replace(
            src,
            "PolicySlack()<6.",
            "(NoEnd()?Now()-lastCompletion>=.45:PolicySlack()<6.)",
        )
        src = replace(src, "8350.:8450.", "8600.:8700.")
        src = replace(src, "4300.-lag+200.+100.", "4400.-lag+200.+150.")
        src = replace(src, "    if(lag>1800. && shortRise< -600.)budget+=400.;", "")
    return src, deadline, link
