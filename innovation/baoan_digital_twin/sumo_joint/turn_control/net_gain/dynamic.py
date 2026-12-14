"""Synthetic passing truck along a parallel offset of each SUMO trace."""

import shutil

import numpy as np
from channels import INPUT, POS, ready, sha, signature, track
from continuous.stream_audit import load
from moving import scene
from paired_rt import dr
from run_net import LOCAL, OUT
from shadow import intersects
from summary import save


def poses(route):
    q = track(route)
    xy = np.column_stack([q.x, q.y])
    arc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    yaw = np.unwrap(np.deg2rad(90 - q.angle))
    u = np.column_stack([np.cos(yaw), np.sin(yaw)])
    # Extend the tangent before/after the recorded road. Hold the original
    # stationary samples in the ego track but interpolate on unique distances.
    distance, ind = np.unique(arc, return_index=True)
    abscissa = arc - 45.0 + 2.5 * q.t
    ref = np.column_stack([np.interp(abscissa, distance, xy[ind, k]) for k in range(2)])
    ref += (
        np.minimum(abscissa, 0.0)[:, None] * u[0]
        + np.maximum(abscissa - arc[-1], 0.0)[:, None] * u[-1]
    )
    theta = np.interp(abscissa, distance, yaw[ind])
    direction = np.column_stack([np.cos(theta), np.sin(theta)])
    truck = ref + 3.5 * direction[:, [1, 0]] * [1, -1]
    # Separating axes of both vehicles, 4.8 x 2.0 and 10 x 2.5 metres.
    axes = [u, u[:, [1, 0]] * [1, -1], direction, direction[:, [1, 0]] * [1, -1]]

    def dot(a, b):
        return np.abs(np.sum(a * b, axis=1))

    gaps = [
        dot(axis, truck - xy)
        - sum(w * dot(axis, b) for w, b in zip([2.4, 1.0, 5.0, 1.25], axes))
        for axis in axes
    ]
    clearance = np.max(gaps, axis=0)
    assert clearance.min() > 0, (route, clearance.min())
    speed = np.r_[q.speed[0] + 2.5, np.linalg.norm(np.diff(truck, axis=0), axis=1) * 10]
    return [
        {
            "t": r.t,
            "ego_x": r.x,
            "ego_y": r.y,
            "ego_speed": r.speed,
            "ego_yaw": yaw[j],
            "lead_x": truck[j, 0],
            "lead_y": truck[j, 1],
            "lead_yaw": theta[j],
            "lead_speed": speed[j],
            "gap": clearance[j],
        }
        for j, r in enumerate(q)
    ]


def prepare(route):
    name = f"R{route}"
    original = INPUT / name
    d = LOCAL / name
    rows = poses(route)
    scene(rows, True, directory=d)
    # Keep the exact mobility and EKF of the original simulation.
    for f in ["mobility.csv", "ekf.csv"]:
        shutil.copyfile(original / f, d / f)
    links = load(d, "channels.csv")
    static = load(original, "channels.csv")
    assert len(links) == len(static) == 32 * (len(rows) + 10)
    blocked = set()
    for x, y in zip(links, static):
        assert all(
            x[k] == y[k]
            for k in ("time_s", "tx", "rx", "radio", "frequency_hz", "bandwidth_hz")
        )
        i = int(x["tx"])
        j = round(float(x["time_s"]) * 10)
        if x["rx"] != "0" or j >= len(rows):
            continue
        if i > 1:
            assert abs(float(x["distance_m"]) - float(y["distance_m"])) < 1e-4
            if y["los"] == "1" and x["los"] == "0":
                blocked.add((j, i))
    count = 0
    with (d / "obstacle.txt").open("w") as f:
        for tick in range(316, round(rows[-1]["t"] * 100), 10):
            j = tick // 10
            r = rows[j]
            assert 0 <= tick / 100 - r["t"] <= 0.101
            masks = [
                sum(1 << (i - 2) for i in range(2, 7) if intersects(r, POS[i], h / 10))
                for h in range(11)
            ]
            count += bool(masks[0])
            print(r["t"], *masks, file=f)
    save(OUT / (name + "_traffic.csv"), rows)
    (d / "READY").write_text("complete\n")
    return {
        "case": name,
        "seconds": rows[-1]["t"],
        "geometry_ticks": count,
        "blocked_link_ticks": len(blocked),
        "min_gap": round(min(r["gap"] for r in rows), 4),
        "max_speed": round(max(r["lead_speed"] for r in rows), 3),
        "channel": signature(d)["channels.csv"],
        "cue": sha(d / "obstacle.txt"),
        "ego": sha(d / "mobility.csv"),
        "traffic": sha(OUT / (name + "_traffic.csv")),
    }


if __name__ == "__main__":
    from verify_net import require_gate

    require_gate()
    ready()
    dr.set_thread_count(2)
    stats = [prepare(i) for i in range(1, 7)]
    save(OUT / "geometry.csv", stats)
