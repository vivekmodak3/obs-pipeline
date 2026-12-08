#!/usr/bin/env python3
import csv, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = os.path.expanduser("~/obs-pipeline/results")
PR = ["P0", "P1", "P2", "P3"]


def load(name):
    with open("%s/%s.csv" % (R, name)) as f:
        return [dict((k, float(v)) for k, v in r.items()) for r in csv.DictReader(f)]


runs = {"No shedding": load("noshed"), "With controller": load("shed")}
fig, ax = plt.subplots(3, 1, figsize=(10, 11), sharex=True)

for name, rows in runs.items():
    t = [r["t"] for r in rows]
    ax[0].plot(t, [sum(r[p + "_sent"] for p in PR[1:]) for r in rows], label=name + ": delivered")
ref = runs["With controller"]
ax[0].plot([r["t"] for r in ref], [sum(r[p + "_gen"] for p in PR[1:]) for r in ref], "k--", label="offered (P1-P3)")
ax[0].axhline(1000, color="red", ls=":", label="bulk shard limit (1000 rec/s)")
ax[0].set_ylabel("records/sec")
ax[0].set_title("Bulk lane: offered vs delivered")
ax[0].legend(loc="upper left")

ax[1].step([r["t"] for r in ref], [r["level"] for r in ref], where="post")
ax[1].set_ylabel("shed level")
ax[1].set_yticks([0, 1, 2, 3, 4])
ax[1].set_title("Controller shed level (hysteresis)")

for name, rows in runs.items():
    t = [r["t"] for r in rows]
    for p, style in (("P0", "-"), ("P1", "--")):
        cum, acc = [], 0
        for r in rows:
            acc += r[p + "_lost"] + r[p + "_qdrop"]
            cum.append(acc)
        ax[2].plot(t, cum, style, label="%s %s cumulative loss" % (name, p))
ax[2].set_ylabel("records lost")
ax[2].set_xlabel("seconds")
ax[2].set_title("Critical-lane loss (P0 must stay at 0)")
ax[2].legend(loc="upper left")

plt.tight_layout()
plt.savefig(R + "/shedding_demo.png", dpi=130)

lines = ["| Run | Priority | Generated | Delivered | Shed (intentional) | Lost (unintentional) | Delivery % |",
         "|---|---|---:|---:|---:|---:|---:|"]
for name, rows in runs.items():
    for p in PR:
        g = sum(r[p + "_gen"] for r in rows)
        s = sum(r[p + "_sent"] for r in rows)
        sh = sum(r[p + "_shed"] for r in rows)
        lo = sum(r[p + "_lost"] + r[p + "_qdrop"] for r in rows)
        lines.append("| %s | %s | %d | %d | %d | %d | %.2f |" % (name, p, g, s, sh, lo, 100.0 * s / g if g else 0))
    lines.append("| %s | P0 max latency (ms) | | %d | | | |" % (name, max(r["p0_lat_ms_max"] for r in rows)))
with open(R + "/summary.md", "w") as f:
    f.write("\n".join(lines) + "\n")
print("\n".join(lines))
