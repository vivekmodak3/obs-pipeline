# Results analysis

Source data: `results/summary.md`, `results/controller.log`, `results/noshed.csv`, `results/shed.csv`.
Each mode was run **once** for 180 s (30 s baseline, 90 s at 5x P2/P3 load, 60 s baseline). These are single runs, not statistics. Loss figures use the `Reported loss` column of `summary.md`, which has small reconciliation gaps (see section 4 of `RESULTS_AND_LIMITATIONS.md`).

## Headline numbers

| Metric | No shedding | With controller |
|---|---:|---:|
| P0 lost | 0 | 0 |
| P0 max latency | 1,938 ms | 1,035 ms |
| P1 delivered | 72.5% | 95.0% |
| P2 delivered | 74.1% | 45.3% |
| P3 delivered | 49.6% | 28.0% |
| Unintentional loss (P1+P2+P3) | 85,885 | 6,348 (-92.6%) |
| Intentional shed (P2+P3) | 0 | 131,167 |
| Total bulk records delivered | 143,345 | 91,921 (-35.9%) |

**Reading this correctly:**
- P0 is reported as 100.06% in `summary.md` because sent can exceed generated at the reporting-window edges. The meaningful number is **0 lost**.
- The controller did not increase throughput. It replaced random loss with chosen loss. P1 delivery rose 22 points; P2 and P3 deliberately gave up volume.
- Total delivered fell by about 36%. Part of that is correct shedding during the spike, and part is a controller flaw described below.

## Controller behavior (from `controller.log`)

Times are seconds into the run (the run started at about 14:47:26). The spike ran from about t=30 to t=120.

| Time | Log event | Interpretation |
|---|---|---|
| t≈41 | ESCALATE to L1 | About 11 s after the spike began. Bulk-lane loss happened during this window. |
| t≈47 | ESCALATE to L2 | Throttling stopped. |
| t≈68 | RECOVER to L1 | Reasonable: L1 admits about 600/s against a 1,000/s limit. |
| t≈88 | RECOVER to L0 | **Premature.** The spike lasted another 32 s, with offered load about 2,100/s. |
| t≈103 | ESCALATE to L1 (flaps=1) | Saturation returned. |
| t≈109 | ESCALATE to L2 (flaps=2) | Recovery delay is now 20 s x 2^2 = 80 s. |
| t≈109 to 180 | Held at L2 | The 80 s calm requirement did not complete before the run ended. |

## Finding 1: the control signal is measured after shedding

Throttle ratio and queue fill describe the load that was **admitted**, not the load that was **offered**. Once shedding works, both signals look healthy, so the controller cannot tell that demand is still high. It stepped down to L0 while the spike was still running, saturation returned, and the flap penalty then held it at L2 for the rest of the run.

**Consequence:** about 60 s at L2 during baseline load (P2 shed about 90%, P3 shed 100%). My estimate from the 10-second samples is roughly 23k P2 and P3 records shed unnecessarily.

**Fix (design, not implemented):** add a feed-forward check before any recovery step. Estimate `offered_rate x admit_fraction(next_level)` and step down only if it is below about 80% of the lane capacity. Offered rate is available at the gateway as the pre-shed counter (`*_gen` in the CSV).

## Finding 2: detection delay

About 11 s passed between the start of the spike and the first escalation. Part of that time is simply how long the bulk lane took to saturate (`shed.csv` shows no throttling at t=31 s and full throttling by t=41 s). The rest is detection latency: a 1 s reporting interval, a 1 s controller poll and a 2 s gateway poll of the level. Most of the 630 P1, 3,706 P2 and 2,012 P3 records lost in the controller run were probably lost in this window, but the data does not separate them. Faster detection would need a shorter reporting interval, or the gateway reacting to local queue fill without waiting for the controller.

## Finding 3: P0 latency under bulk saturation

P0 had zero loss, but its max latency rose to about 1 s while the bulk lane was throttling. P0 sent counts also arrived in bursts (for example 38 to 40 in a second against 20 generated), which suggests delayed sends catching up. Hypothesis: the PoC runs both lanes in one Python process on one network path, so the lanes share fate in ways the production design would not (separate pods per lane). This was not isolated experimentally.

## Limitations

- Single run per mode, so there are no confidence intervals. The shed decision for P2 is random per record.
- 1-shard streams. The 1,000 records/s limit stands in for storage saturation; this proves behavior, not 500k/s throughput.
- The controller is a script reading a local signal file, not Lambda plus CloudWatch.
- The run ended before the controller could recover to L0.

## What I would change next

1. Add the feed-forward recovery check (Finding 1).
2. Run P0 and bulk lanes as separate processes and re-measure P0 latency (Finding 3).
3. Extend the baseline tail to 5 minutes to show full recovery to L0.
4. Repeat each mode several times and report ranges.
