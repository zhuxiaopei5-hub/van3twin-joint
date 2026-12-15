"""Causal queue replay. Takes no stream length, end time, or decoder output."""

from capacity.capacity_model import forecast_clock, predict


class AgeQueue:
    def __init__(self, p, revision):
        self.revised = revision == 4
        self.third = revision == 5
        self.last = -51
        self.left = 0
        self.p = p
        self.history = []
        self.times = []

    def choose(self, t, nom, word, k, pending):
        j = len(self.times)
        p = self.p
        if not k:
            self.rate = predict(p, word, j >= 10 and t - self.times[-10] > 2100)
        self.times.append(t)
        f = forecast_clock(p, nom, word, k) + (20 if p == 150 else 0)
        lag = f - 3160 - j * p
        short = lag - self.history[-15] if j >= 15 else 0
        long = lag - self.history[-40] if j >= 40 else 0
        self.history.append(lag)
        head = pending[0]
        age = f - 3160 - p * head
        debt = (j + 1 - head) * p
        clear = (word >> 29) & 3 == 1
        if self.third:
            if p == 150:
                if (
                    lag > 9500
                    and (word >> 29) & 3 != 2
                    and short < 750
                    and long > 700
                    and j - self.last > 50
                ):
                    self.last = j
                    self.left = 20
                budget = (
                    4800
                    if lag < 3500
                    else 7000
                    if lag < 6000
                    else 8600
                    if lag < 7500
                    else 8700
                ) - lag
                if self.left:
                    budget = 3000
                    self.left -= 1
                if 7500 < lag < 9400 and abs(long) < 60 and abs(short) < 100:
                    budget += 300
                if clear and abs(short) < 150 and long < 350 and lag < 7500:
                    budget = max(budget, 8000 - lag)
                boost = False
            else:
                budget = 4600 + 150 * (self.rate - 4) - lag
                boost = clear and short < -350 and age < 4550
        elif self.revised and p == 150:
            if (
                lag > 9500
                and (word >> 29) & 3 != 2
                and short < 750
                and long > 700
                and j - self.last > 50
            ):
                self.last = j
                self.left = 20
            boost = False
            if lag < 7000:
                budget = 7000 - lag
            elif lag < 9500:
                steady = clear and abs(short) < 100 and abs(long) < 200
                budget = (8750 if steady else 8350) - lag
            else:
                budget = min(3000, 12750 - lag) if self.left else 0
            if self.left:
                self.left -= 1
        elif p == 150:
            budget = max(4800, 8500 - max(0, long) / 2) - lag
            boost = clear and abs(short) < 150 and age < 8950
        else:
            budget = 4600 + 150 * (self.rate - 4) - lag
            boost = clear and short < -350 and age < (4550 if self.revised else 4900)
        if debt <= 3000 and (boost or debt <= budget):
            return next((i for i in pending if 4160 + p * i >= f), head)
        return head
