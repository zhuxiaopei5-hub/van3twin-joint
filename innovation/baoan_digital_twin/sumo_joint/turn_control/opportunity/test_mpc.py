"""Exhaustive small instances and traces with the future removed."""

import shutil
import subprocess
import tempfile
import unittest
from itertools import permutations
from pathlib import Path

from design_mpc import ARMS, FLAGS
from horizon.accounting import no_end
from replay_mpc import continuation, order
from window import select


class TestMpc(unittest.TestCase):
    def test_optimality(self):
        for p in (150, 200):
            for j in (0, 3, 3000 // p):
                # The first j positions served blocks 1 through j.
                queue = [0, *range(j + 1, j + 5)]
                for f in (4160, 4160.01, 4500 + j * p, 8000, 12000):
                    options = []
                    for path in permutations(queue, 3):
                        remaining = queue.copy()
                        score = 0.0
                        for i, x in enumerate(path):
                            t = f + i * 220
                            head = remaining[0]
                            if x != head:
                                live = [a for a in remaining if 4160 + p * a >= t]
                                if (
                                    not live
                                    or x != live[0]
                                    or (j + i + 1 - head) * p > 3000
                                ):
                                    break
                                score -= (
                                    (
                                        max(0, t - 3160 - p * head)
                                        / (9800 if p == 150 else 5100)
                                    )
                                    ** 4
                                    * 220
                                    / p
                                )
                            score += t <= 4160 + p * x
                            remaining.remove(x)
                        else:
                            options.append((score, -path[0]))
                    score, neg = max(options)
                    snapshot = queue.copy()
                    self.assertAlmostEqual(
                        select(p, j, f, 220, queue, value=True), score
                    )
                    self.assertEqual(select(p, j, f, 220, queue), -neg)
                    self.assertEqual(queue, snapshot)

    @unittest.skipUnless(shutil.which("c++"), "C++17 compiler unavailable")
    def test_paths(self):
        # Compare the actual compiled recurrence with direct path enumeration.
        code = Path(__file__).with_name("plan.inc").read_text()
        recurrence = code[code.index("uint32_t SitePath") : code.index("struct Value")]
        source = (
            """
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <vector>
#include <cstdint>
#include <random>
struct Fixture {
 std::array<double,7> rssi,slope,untilBlock;
 bool Shadow(unsigned n)const{return untilBlock[n]<0;}
"""
            + recurrence
            + """
};
int main(){
 std::mt19937 rng(721);
 for(int count=0;count<1000;count++){
   Fixture f{};
   std::vector<unsigned> action;
   std::array<double,7> score{};
   for(unsigned i=2;i<=6;i++){
     if(rng()%2)action.push_back(i);
     f.rssi[i]=-63.-(rng()%120)/10.;
     f.slope[i]=(int(rng()%31)-15)/10.;
     f.untilBlock[i]=(int(rng()%8)-2)/10.;
     score[i]=rng()%400;
   }
   auto cost=[&](unsigned a,unsigned b,int h){
     double db=f.rssi[b]+std::clamp(h*f.slope[b],-1.6,.6);
     return 115.*(a!=b)+600./(1+std::exp((db+69.)/1.55))
           +140.*(f.untilBlock[b]<=h*.1);
   };
   unsigned expected=0;
   double best=1e12;
   for(auto a:action)for(auto b:action)for(auto c:action){
      double value=score[a]+(cost(a,b,1)+cost(b,c,2));
      if(value<best){best=value;expected=a;}
   }
   assert(f.SitePath(action,score)==expected);
 }
}
"""
        )
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "test"
            subprocess.run(
                ["c++", "-std=c++17", "-x", "c++", "-", "-o", str(exe)],
                input=source,
                text=True,
                check=True,
            )
            subprocess.run([str(exe)], check=True)

    def test_causality(self):
        for arm in FLAGS:
            self.assertTrue(no_end({"mode": ARMS[arm][1], "revision": 6}))
            for p in (150, 200):
                g = [
                    (3160 + i * (p + 20), 3500 + i * (p + 20), 1 << 29, 0, 0)
                    for i in range(180)
                ]
                ids = order(g, p, arm)
                self.assertEqual(ids[:115], order(g[:115], p, arm))
                self.assertEqual(len(set(ids)), len(ids))
                self.assertTrue(all(i * p + 3160 <= x[0] for i, x in zip(ids, g)))

    def test_mixed(self):
        r = {"plan": 15, "mode": 0}

        def value(w, used, t=3160):
            return continuation([], [], t, 150, w, 0, r, used)

        mixed = (1 << 21) | (1 << 18)
        self.assertEqual(value(mixed, 320), 0)
        self.assertEqual(value(mixed, 1, 3150), 0)
        self.assertEqual(value(1 << 21, 1), 0)
        self.assertEqual(value(1 << 18, 1), 0)
        self.assertEqual(value(mixed, 1), 1)

    def test_bound(self):
        for p in (150, 200):
            j = 3000 // p
            self.assertEqual(select(p, j, 7060, 210, [0, j + 1]), 0)
            self.assertEqual(select(p, j - 1, 7060, 210, [0, j]), j)


if __name__ == "__main__":
    unittest.main()
