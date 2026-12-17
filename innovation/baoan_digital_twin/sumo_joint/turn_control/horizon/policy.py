"""State is per stream. No end time, route, ground truth or total length input."""

from capacity.capacity_model import forecast_clock, predict


class Horizon:
    def __init__(self, p, revision=1):
        self.revised = revision == 2
        self.p = p
        self.times = []
        self.history = []
        self.last = -51
        self.left = 0

    def choose(self, t, nom, w, k, pending, *, burst=True, stable=True):
        j = len(self.times)
        p = self.p
        if not k:
            self.rate = predict(p, w, j >= 10 and t - self.times[-10] > 2100)
        self.times.append(t)
        f = forecast_clock(p, nom, w, k) + (20 if p == 150 else 0)
        lag = f - 3160 - j * p
        short = lag - self.history[-15] if j >= 15 else 0
        long = lag - self.history[-40] if j >= 40 else 0
        self.history.append(lag)
        q = w >> 29 & 3
        if p == 150:
            cap = (
                4800
                if lag < 3500
                else 7000
                if lag < 6000
                else 8350
                if lag < 7500
                else 8450
            ) - lag
            if self.revised and lag >= 6000:
                cap += 250
            if (
                burst
                and lag > 9500
                and q != 2
                and short < 750
                and long > 700
                and j - self.last > 50
            ):
                self.last = j
                self.left = 20
            if self.left:
                cap = 3000
                self.left -= 1
            if stable and 7500 < lag < 9400 and abs(long) < 60 and abs(short) < 100:
                cap += 300
        else:
            cap = 4300 - lag + 200 + 100 * (self.rate - 4)
            if self.revised:
                cap = 4400 - lag + 200 + 150 * (self.rate - 4)
            if (
                burst
                and lag >= 3900
                and q == 0
                and not (w >> 24 & 7)
                and abs(short) < 600
            ):
                cap = 3000
            if not self.revised and stable and lag > 1800 and short < -600:
                cap += 400
        head = pending[0]
        if (j + 1 - head) * p <= min(3000, cap):
            return next((i for i in pending if 4160 + p * i >= f), head)
        return head
