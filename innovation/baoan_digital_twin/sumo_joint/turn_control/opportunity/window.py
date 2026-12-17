"""Finite-horizon packet ordering, independent of the old queue's age bins."""

from capacity.capacity_model import forecast_clock, predict


def select(p, j, f, interval, waiting, depth=3, value=False):
    # Opportunity to serve old work if it were postponed, in units of one second.
    target = 9800 if p == 150 else 5100

    def visit(i, left):
        head = waiting[0]
        finish = f + i * interval
        earliest = next((x for x in waiting if 4160 + p * x >= finish), head)
        actions = [head]
        if head != earliest and (j + i + 1 - head) * p <= 3000:
            actions.append(earliest)
        best = -1e30
        for x in actions:
            credit = int(finish <= 4160 + p * x)
            if x != head:
                # Convex potential penalizes accumulating age near the tail target.
                age = finish - 3160 - head * p
                credit -= (max(0, age / target) ** 4) * (interval / p)
            pos = waiting.index(x)
            waiting.pop(pos)
            if left > 1 and waiting:
                credit += visit(i + 1, left - 1)[0]
            waiting.insert(pos, x)
            if credit > best + 1e-10:
                best, choice = credit, x
        return best, choice

    return visit(0, depth)[0 if value else 1]


class Window:
    def __init__(self, p, constant=False):
        self.p = p
        self.times = []
        self.constant = constant

    def choose(self, t, nom, word, k, pending):
        j = len(self.times)
        p = self.p
        if not k:
            self.rate = (
                4.0
                if self.constant
                else predict(p, word, j >= 10 and t - self.times[-10] > 2100)
            )
        self.times.append(t)
        f = forecast_clock(p, nom, word, k) + (20 if p == 150 else 0)
        return select(p, j, f, 1000 / self.rate, pending)
