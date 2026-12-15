"""Build a local extension of the frozen VaN3Twin binary, without editing its sources."""

import json
import subprocess
from pathlib import Path

from joint import VAN, paths
from validate import sha

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / "local/turn"
BIN = ROOT / "controller"


def replace(s, x, y):
    assert s.count(x) == 1, x
    return s.replace(x, y)


def build(
    *,
    trust=False,
    stability=False,
    selective=False,
    exit_control=False,
    continuous=False,
    bounded=False,
    service=False,
    forecast=False,
    proactive=False,
    net_gain=False,
    refill=False,
    timely=False,
    queue_limits=False,
    recovery=False,
    urgent=False,
    coverage=False,
    due=False,
    age_slack=False,
    rate_queue=False,
    confidence=False,
    loss=False,
    loss_radio=False,
    rolling=False,
    ceilings=False,
    capacity=False,
    horizon=False,
    decision=False,
):
    if decision:
        horizon = 5
    if horizon:
        capacity = True
    if ceilings:
        rolling = True
    if rolling or capacity:
        loss = True
    if loss_radio:
        loss = True
    if loss:
        confidence = True
    if confidence:
        rate_queue = True
    if rate_queue:
        age_slack = True
    if age_slack:
        due = True
    if due:
        coverage = True
    if coverage:
        urgent = True
    if urgent:
        recovery = True
    if recovery:
        queue_limits = True
    if queue_limits:
        timely = True
    if timely:
        refill = True
    if refill:
        net_gain = True
    if net_gain:
        proactive = True
    if proactive:
        assert not forecast
        service = True
    if forecast:
        service = True
    if service:
        assert not bounded
        continuous = True
    if bounded:
        continuous = True
    if continuous:
        exit_control = True
    if exit_control:
        selective = True
    if selective:
        stability = True
    if stability:
        trust = True
    root = ROOT / "trust" if trust else ROOT
    if stability:
        root = ROOT / "stability"
    if selective:
        root = ROOT / "selective"
    if exit_control:
        root = ROOT / "exit_control"
    if continuous:
        root = ROOT / ("bounded" if bounded else "continuous")
    if service:
        root = ROOT / "service"
    if forecast:
        root = ROOT / "forecast"
    if proactive:
        root = ROOT / "proactive"
    if net_gain:
        root = ROOT / "net_gain"
    if refill:
        root = ROOT / "refill"
    if timely:
        root = ROOT / "timely"
    if queue_limits:
        root = ROOT / "queue_limits"
    if recovery:
        root = ROOT / "recovery"
    if urgent:
        root = ROOT / "urgent"
    if coverage:
        root = ROOT / "coverage_guard"
    if due:
        root = ROOT / "due"
    if age_slack:
        root = ROOT / "age_slack"
    if rate_queue:
        root = ROOT / "rate_queue"
    if confidence:
        root = ROOT / "confidence"
    if loss:
        root = ROOT / ("loss_radio" if loss_radio else "loss")
    if rolling:
        root = ROOT / "rolling"
    if ceilings:
        root = ROOT / "ceilings"
    if capacity:
        root = ROOT / "capacity"
    if horizon in (3, 4, 5):
        root = ROOT / ("yield_control" if horizon == 3 else f"yield_v{horizon-2}")
    elif horizon:
        root = ROOT / ("horizon2" if horizon == 2 else "horizon")
    if decision:
        root = ROOT / "decision"
    binary = root / "controller"
    root.mkdir(exist_ok=True, parents=True)
    src = (VAN / "rescue.cc").read_text()
    src = replace(
        src, '#include "motion_reader.inc"', '#include "motion_reader.inc"\n#include "intent.inc"'
    )
    src = replace(
        src, "m.target=Plan(Choose())", "m.target=variant?TurnPlan(Choose()):Plan(Choose())"
    )
    src = replace(
        src,
        "probeMode?Demand(seq,m.target):0",
        "probeMode?(variant?TurnPoll(seq,m.target):Demand(seq,m.target)):0",
    )
    src = replace(
        src,
        "cmd.Parse(argc,argv);",
        """cmd.AddValue("variant","intent and scheduling flags",e.variant);
 cmd.AddValue("intentFile","Causal direction scores",e.intentFile);
 cmd.Parse(argc,argv);
 if(e.variant){e.intentIn.open(e.intentFile);NS_ABORT_MSG_IF(!e.intentIn,"Missing intent file");}""",
    )
    src = replace(
        src,
        "e.decisions.open(",
        """if(e.variant){
   e.turnLog.open(e.output+"/turn.csv");
   e.turnLog<<"t,left,right,approach,yaw,lead,reference,site,proposal,confidence,active\\n";
 }
 e.decisions.open(""",
    )
    deadline = (VAN / "deadline.inc").read_text()
    deadline = replace(
        deadline,
        "m.count=LinkBlocks(m.target)<<14;",
        "m.count=((variant?TurnLimit(m.target):LinkBlocks(m.target))<<14) | (useTurn?1u<<17:0);",
    )
    # Reuse the same report for bounded new work behind short repairs. Deduct
    # both upcoming NIC service and bytes before granting further source blocks.
    deadline = replace(deadline, "void RepairBatch(Message m)", "uint32_t RepairBatch(Message m)")
    deadline = replace(deadline, "nextGrant=Now()+.02;", "nextGrant=Now()+.02;return used;")
    deadline = replace(
        deadline,
        "GrantFit(const Message& m)const",
        "GrantFit(const Message& m,uint32_t prefix=0)const",
    )
    deadline = replace(
        deadline, "room=RemainingPackets(), used=0", "room=RemainingPackets(), used=prefix"
    )
    src = replace(
        src,
        "if(deadlineMode && repair){RepairBatch(m);continue;}",
        """uint32_t prefix=0;
     if(deadlineMode && repair){
       prefix=RepairBatch(m);
       if(!(variant&2)||!(m.count&(1u<<17))||prefix==0||prefix>=320||issuedEnd>=totalFrames)continue;
       repair=false;
     }""",
    )
    src = replace(src, "k=GrantFit(m);", "k=GrantFit(m,prefix);if(prefix)k=std::min(k,3u);")
    src = replace(src, "(m.count*ratio+2*k)", "(prefix+m.count*ratio+2*k)")
    if trust:
        intent = (HERE / "intent.inc").read_text()
        intent = replace(
            intent,
            "  uint32_t site=0;",
            "  if(variant&120)return EvidencePlan(reference);\n  uint32_t site=0;",
        )
        link = (HERE / "trust/link.inc").read_text()
        if stability:
            link = replace(link, "  proposal=7;", "  site=StableSite(site);\n  proposal=7;")
            link = replace(link, "if(variant&8){", "if((variant&8)&&!Calm()){")
            link = replace(
                link, "if((variant&8)&&strongest){", "if((variant&8)&&strongest&&!Calm()){"
            )
            link = replace(
                link,
                "if(variant&16){",
                "if((variant&16)&&!Calm()&&(!(variant&4096)||Pressured())){",
            )
            link = replace(
                link, "  evidenceLog<<Now()", "  GuardGrant(site);\n  evidenceLog<<Now()"
            )
            link += (HERE / "stability/cost.inc").read_text()
            if selective:
                # Isolate the revised rule from the frozen COST29887 executable.
                assert link.count("void GuardGrant(") == 1
                link = (
                    link.split("void GuardGrant(")[0] + (HERE / "stability/burst.inc").read_text()
                )
            if exit_control:
                link += (HERE / "exit_control/scheduler.inc").read_text()
                deadline = replace(
                    deadline,
                    "(useTurn?1u<<17:0);",
                    "(useTurn?1u<<17:0) | (ExitRisk(m.target)<<18);",
                )
                src = replace(
                    src,
                    "if(prefix)k=std::min(k,3u);",
                    "if(prefix)k=std::min(k,3u);k=ExitLimit(m,prefix,k);",
                )
                src = replace(
                    src,
                    "e.turnLog.open(",
                    'e.exitLog.open(e.output+"/exit.csv");e.exitLog<<std::setprecision(12)<<"t,seq,risk,fit,limit,debt,pending,prefix,reserve,capacity,issued\\n";\n   e.turnLog.open(',
                )
            src = replace(
                src, "   if(m.kind==6){parity", "   ObserveDelivery(m);\n   if(m.kind==6){parity"
            )
            src = replace(
                src,
                "e.turnLog.open(",
                'e.costLog.open(e.output+"/cost.csv");e.costLog<<std::setprecision(12)<<"t,serving,last_data,samples,loss,next,chosen,consistent,gain,cost,peak_debt,peak_loss\\n";\n   e.turnLog.open(',
            )
        if continuous:
            from continuous.build_stream import adapt

            src, deadline, link, intent = adapt(src, deadline, link, intent, replace)
            if service:
                from service.extend import extend

                src, deadline = extend(src, deadline, replace)
            if forecast:
                from service.extend import add_forecast

                src = add_forecast(src, replace)
            if proactive:
                from proactive.build import adapt as match_inputs

                src, intent = match_inputs(src, intent, replace)
            if net_gain:
                from net_gain.build import adapt as net_policy

                src = net_policy(src, replace)
            if refill:
                from refill.build import adapt as allow_refill

                src = allow_refill(src, replace)
            if timely:
                from timely.build import adapt as reorder

                src = reorder(src, replace)
                deadline = replace(
                    deadline, '     ++counts["repair_frame_attempts"];QueueFrame(n,frame,ready);',
                    """     if(mode&8192){
       NS_ABORT_MSG_IF(frame.seq>=(1u<<23),"Repair index overflow");
       frame.seq|=(sourceId[m.last/sourceK]-2)<<23;
     }
     ++counts["repair_frame_attempts"];QueueFrame(n,frame,ready);""",
                )
            if queue_limits:
                from queue_limits.build import extend as limit_queue

                src = limit_queue(src, replace)
            if recovery:
                from recovery.build import extend as add_recovery

                src = add_recovery(src, replace)
            if urgent:
                from urgent.build import extend as add_urgent

                src = add_urgent(src, replace)
            if coverage:
                from coverage_guard.build import extend as add_coverage

                src, link, deadline = add_coverage(src, link, deadline, replace)
            if due:
                from due.build import extend as add_due

                src = add_due(src, replace)
            if age_slack:
                from age_slack.build import extend as add_age

                src = add_age(src, replace)
            if rate_queue:
                from rate_queue.build import extend as add_rate

                src = add_rate(src, replace)
            if confidence:
                from confidence.build import extend as add_confidence

                src = add_confidence(src, replace)
            if loss:
                from loss.build import extend as add_loss

                src = add_loss(src, replace)
            if capacity:
                from capacity.build import extend as add_capacity

                src = add_capacity(src, replace)
            if rolling:
                from rolling.build import extend as add_rolling

                src, deadline = add_rolling(src, deadline, replace)
            if loss_radio:
                from loss.radio_build import extend as add_radio

                src, deadline = add_radio(src, deadline, replace)
            if bounded:
                from continuous.build_stream import add_bound

                link = add_bound(link, replace)
            if horizon:
                from horizon.build import extend as add_horizon

                src, deadline, link = add_horizon(src, deadline, link, replace, min(2, horizon))
                if horizon in (3, 4, 5):
                    from yield_control.build import extend as add_yield

                    src, deadline = add_yield(src, deadline, replace, horizon - 2)
                    if decision:
                        from opportunity.build import extend as add_plan

                        src, deadline = add_plan(src, deadline, replace)
            (root / "stream.inc").write_text((HERE / "continuous/stream.inc").read_text())
        (root / "intent.inc").write_text(intent + link)
        src = replace(
            src,
            "e.turnLog.open(",
            """e.evidenceLog.open(e.output+"/links.csv");
   e.evidenceLog<<std::setprecision(12)<<"t,prior,weight,lead,strongest,site,proposal";
   for(int n=2;n<=6;n++)e.evidenceLog<<",time"<<n<<",dbm"<<n<<",ema"<<n;
   e.evidenceLog<<"\\n";
   e.turnLog.open(""",
        )
    if ceilings:
        from ceilings.instrument import instrument

        src = instrument(src, replace)
    (root / "turn.cc").write_text(src)
    (root / "deadline.inc").write_text(deadline)
    libs = paths.NS / "build/lib"
    names = sorted(
        {
            Path(k).name
            for k in json.loads((VAN / "reference-libraries.json").read_text())
            if "libns3-dev-" in k and k.endswith(".so")
        }
    )
    args = [
        "g++",
        "-std=gnu++17",
        "-O2",
        "-DNDEBUG",
        "-DNS3_BUILD_PROFILE_OPTIMIZED",
        "-DHAVE_GSL",
        "-DHAVE_LIBXML2",
        "-DHAVE_SQLITE3",
        "-I" + str(HERE),
        "-I" + str(VAN),
        "-I" + str(VAN / "include"),
        "-I" + str(paths.U / "include/libxml2"),
        "-I" + str(paths.U / "include/opencv4"),
        "-idirafter",
        str(paths.U / "include"),
        "-include",
        "cstdint",
        "-include",
        "limits",
        "-include",
        "algorithm",
        "turn.cc",
        "-o",
        "controller.new",
        "-Wl,-rpath-link," + paths.LIBS,
        "-Wl,--no-as-needed",
        *[str(libs / n) for n in names],
    ]
    subprocess.run(args, cwd=root, check=True)
    temporary = root / "controller.new"
    if binary.exists() and sha(binary) != sha(temporary):
        print("New executable, a separate cache will be used")
    temporary.replace(binary)
    print("built", sha(binary))


if __name__ == "__main__":
    build()
