"""
Recompute the summary in README.md from the raw samples in results/*/bench_mark_paid.*.json.

Samples i of "original" and "patched" come from the same round of the interleaved loop, so they are paired.
Reports medians, the median of the paired differences, a 95% bootstrap interval for it (10,000 resamples,
fixed seed), and how the medians move across the three thirds of the run (drift check).

  python3 analyze.py [results_dir]
"""
import json
import os
import random
import statistics as st
import sys

root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
rng = random.Random(42)


def boot_ci(diffs, k=10_000):
    meds = sorted(st.median(rng.choices(diffs, k=len(diffs))) for _ in range(k))
    return meds[int(0.025 * k)], meds[int(0.975 * k)]


print(f"{'config':8} {'queries o→p':>12} {'p50 o':>7} {'p50 p':>7} {'Δ p50':>7} {'paired Δ [95% CI] ms':>26} {'thirds o':>20} {'thirds p':>20}")
for cfg in sorted(os.listdir(root)):
    try:
        o = json.load(open(os.path.join(root, cfg, "bench_mark_paid.original.json")))
        p = json.load(open(os.path.join(root, cfg, "bench_mark_paid.patched.json")))
    except FileNotFoundError:
        continue
    d = [b - a for a, b in zip(o["ms"], p["ms"])]
    lo, hi = boot_ci(d)
    mo, mp = st.median(o["ms"]), st.median(p["ms"])
    n = len(o["ms"])
    th = lambda x: "/".join(f"{st.median(x[i * n // 3:(i + 1) * n // 3]):.0f}" for i in range(3))  # noqa: E731
    q = lambda s: "/".join(map(str, sorted(set(s["queries"]))))  # noqa: E731
    print(f"{cfg:8} {q(o) + '→' + q(p):>12} {mo:7.1f} {mp:7.1f} {(mp - mo) / mo * 100:+6.1f}% "
          f"{st.median(d):8.1f} [{lo:6.1f}, {hi:6.1f}]      {th(o['ms']):>20} {th(p['ms']):>20}")
