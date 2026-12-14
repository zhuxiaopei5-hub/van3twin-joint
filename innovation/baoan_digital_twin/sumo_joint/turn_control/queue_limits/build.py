"""Extend admission only. Keep the previous packet format and the radio clocks."""

from pathlib import Path


def extend(src, replace):
    src = replace(
        src,
        "void OrderGrant(uint32_t k,uint32_t prefix){",
        (Path(__file__).parent / "limits.inc").read_text()
        + "\nvoid OrderGrant(uint32_t k,uint32_t prefix){",
    )
    src = replace(
        src,
        "    if(choice==released)choice=oldest;",
        "    if(choice==released)choice=oldest;\n    if(mode&65536)choice=LimitAdvance(choice,oldest,released,issuedEnd/sourceK+j);",
    )
    src = replace(
        src,
        "  Admit(k);\n  m.last=issuedEnd;",
        "  queueReport=m.count;\n  Admit(k);\n  m.last=issuedEnd;",
    )
    return replace(
        src,
        "       Admit(k,prefix);",
        "       queueReport=m.count;\n       Admit(k,prefix);",
    )
