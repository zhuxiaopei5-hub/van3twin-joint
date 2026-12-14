"""A one-second, constant-velocity prediction of truck/LOS intersection."""

import math

from traffic import HEIGHT, LENGTH, WIDTH


def pose(r, who, horizon=0.0):
    yaw = float(r[who + "_yaw"])
    distance = horizon * float(r[who + "_speed"]) + (0.7 if who == "ego" else 0.0)
    return (
        float(r[who + "_x"]) + distance * math.cos(yaw),
        float(r[who + "_y"]) + distance * math.sin(yaw),
        1.8 if who == "ego" else HEIGHT / 2,
    )


def intersects(row, site, horizon):
    center = pose(row, "lead", horizon)
    yaw = float(row["lead_yaw"])

    def local(point):
        dx, dy, dz = [a - b for a, b in zip(point, center)]
        return dx * math.cos(yaw) + dy * math.sin(yaw), -dx * math.sin(yaw) + dy * math.cos(yaw), dz

    lo, hi = 0.0, 1.0
    for a, b, span in zip(local(pose(row, "ego", horizon)), local(site), [LENGTH, WIDTH, HEIGHT]):
        if abs(b - a) < 1e-10:
            if abs(a) > span / 2:
                return False
            continue
        start, end = sorted(((-span / 2 - a) / (b - a), (span / 2 - a) / (b - a)))
        lo, hi = max(start, lo), min(end, hi)
        if hi < lo:
            return False
    return True
