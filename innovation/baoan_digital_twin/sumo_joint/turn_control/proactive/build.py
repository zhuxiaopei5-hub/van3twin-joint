from pathlib import Path


def adapt(src, intent, replace):
    inc = (Path(__file__).parent / "policy.inc").read_text()
    src = replace(src, '#include "intent.inc"', '#include "intent.inc"\n' + inc)
    src = replace(
        src,
        "cmd.Parse(argc,argv);",
        """cmd.AddValue("commonTape","Causal snapshot sequence",e.tapePath);
 cmd.AddValue("cuePath","Current and extrapolated obstruction masks",e.cuePath);
 cmd.AddValue("live","Only share polling schedule",e.live);
 cmd.AddValue("mode","Decision flags",e.mode);
 cmd.Parse(argc,argv);
 e.cues.open(e.cuePath);if(!e.tapePath.empty())e.tape.open(e.tapePath);""",
    )
    src = replace(
        src,
        " open(packets,",
        """ inputs.open(output+"/common.txt");inputs<<std::setprecision(17);
 open(action,"action.csv","time,original,site,prior,limit,now,future,time_to_block");
 open(packets,""",
    )
    src = replace(
        src,
        "UseEstimate(seq);m.target=",
        "UseEstimate(seq);ReadCommon();if(!variant)ReadIntent();m.target=",
    )
    src = replace(src, "if(e.variant){e.intentIn.open", "{e.intentIn.open")
    src = replace(
        src,
        "     if(adaptive)m.seq=",
        "     requests=RecordCommon(requests);\n     if(adaptive)m.seq=",
    )
    src = replace(
        src, "       if(initialParity<0){", "       ScheduleCommon(m);\n       if(initialParity<0){"
    )
    intent = replace(
        intent,
        "void LogTurn(uint32_t reference,uint32_t site){",
        "void LogTurn(uint32_t reference,uint32_t& site){\n  site=SelectCommon(site);",
    )
    return src, intent
