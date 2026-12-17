"""Read the four-observation tracker at causal report instants."""

import json

import mobility as m
import numpy as np
from channels import INPUT, POS
from validate import GATE, sha, track


def estimates(plan):
    stats = {}
    for i in range(1, 7):
        a = m.RAW / f"radar/R{i}.csv"
        b = m.RAW / f"radar/R{i}_z.csv"
        state = np.loadtxt(a, delimiter=",")
        obs = np.loadtxt(b, delimiter=",")[1:]
        q = track(i)
        assert state.shape == (int((q.t[-1] - 0.00375) / 0.02), 18) and np.isfinite(state).all()
        assert np.all(state[:, 17] == 4) and np.allclose(state[:, 11:14].sum(axis=1), 1)
        ticks = obs[:, 0].reshape(-1, 4)
        assert np.allclose(np.diff(ticks, axis=1), 0.00125) and np.allclose(
            np.diff(ticks[:, 0]), 0.02
        )
        assert np.allclose(ticks[:, -1], state[:, 0]) and np.allclose(
            ticks.mean(axis=1), state[:, 1]
        )
        xy = (
            np.c_[np.cos(obs[:, 1]), np.sin(obs[:, 1])] * (obs[:, 3] * np.cos(obs[:, 2]))[:, None]
            + POS[1][:2]
        )
        assert np.allclose(xy.reshape(-1, 4, 2).mean(axis=1), state[:, 2:4], atol=1e-7)

        def truth(t, q=q):
            return np.stack([np.interp(t, q.t, u) for u in (q.x, q.y)], axis=1)

        def rmse(delta):
            return round(float(np.sqrt((delta**2).sum(axis=1).mean())), 5)

        target = truth(state[:, 1])
        raw = rmse(state[:, 2:4] - target)
        assert raw < 6
        stats[i] = {
            "blocks": len(state),
            "raw_rmse_m": raw,
            "ekf_rmse_m": rmse(state[:, 4:6] - target),
            "state": sha(a),
            "observations": sha(b),
        }
        for case in plan:
            if case["route"] != i:
                continue
            offset = case["offset"]
            t = np.arange(316, round(case["seconds"] * 100), 10) / 100
            j = np.searchsorted(state[:, 0], t + offset, side="right") - 1
            rows = np.c_[t, state[j, :2] - offset, state[j, 4:8]]
            assert (
                min(j) >= 0
                and np.all(rows[:, 2] <= rows[:, 1])
                and np.all(rows[:, 1] <= t)
                and max(t - rows[:, 1]) < 0.02001
            )
            np.savetxt(INPUT / case["label"] / "ekf.csv", rows, fmt="%.12g", delimiter=",")
    (m.OUT / "radar.json").write_text(
        json.dumps({"validation": sha(GATE), "routes": stats}, indent=2) + "\n"
    )
