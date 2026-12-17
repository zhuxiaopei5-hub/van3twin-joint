import sys

from audit_conf import audit_phase
from verify_horizon import export, matched

if __name__ == "__main__":
    audit_phase(
        sys.argv[1],
        matched,
        export,
        reference="capacity",
        forecasts=("capacity", "horizon"),
    )
