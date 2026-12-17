from pathlib import Path


def extend(src, deadline, replace):
    inc = (Path(__file__).parent / "admission.inc").read_text()
    src = replace(src, '#include "stream.inc"', '#include "stream.inc"\n' + inc)
    src = replace(
        src,
        "cmd.Parse(argc,argv);",
        """cmd.AddValue("wideScan","Poll all five APs after losing the target",e.wideScan);
 cmd.AddValue("maxWaitMs","Replace stale, unsent blocks (0 means FIFO)",e.maxWaitMs);
 cmd.Parse(argc,argv);""",
    )
    src = replace(
        src,
        " open(packets,",
        ' open(admission,"admission.csv","time_s,transport,source,released");\n open(packets,',
    )
    src = replace(
        src,
        "     if(adaptive)m.seq=",
        "     if(wideScan && !m.target)requests=31;\n     if(adaptive)m.seq=",
    )
    src = replace(src, "       m.last=issuedEnd;", "       Admit(k);\n       m.last=issuedEnd;")
    deadline = replace(deadline, "base<ReleasedFrames()", "base+skipped*sourceK<ReleasedFrames()")
    return src, deadline


def add_forecast(src, replace):
    inc = (Path(__file__).parent / "forecast.inc").read_text()
    src = replace(src, '#include "stream.inc"', '#include "stream.inc"\n' + inc)
    src = replace(
        src,
        "cmd.Parse(argc,argv);",
        """cmd.AddValue("forecastFile","Current geometric crossing flags",e.forecastFile);
 cmd.Parse(argc,argv);
 if(!e.forecastFile.empty()){e.forecast.open(e.forecastFile);NS_ABORT_MSG_IF(!e.forecast,"Missing forecast");}""",
    )
    src = replace(
        src, "     if(adaptive)m.seq=", "     ApplyForecast(requests);\n     if(adaptive)m.seq="
    )
    return replace(
        src, "       if(initialParity<0){", "       BoundForecast(m);\n       if(initialParity<0){"
    )
