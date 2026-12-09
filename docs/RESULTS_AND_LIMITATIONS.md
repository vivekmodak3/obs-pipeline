# PoC Results, Interpretation and Limitations

## 1. Purpose

This document records the evidence produced by the existing functional PoC.

The challenge target is 500,000 metrics/sec. The current experiment does not validate that throughput target.

## 2. Recorded results

Values below are copied from the existing `results/summary.md`.

| Run | Priority | Generated | Delivered (sent) | Intentional shed | Reported loss | Reported delivery % |
|---|---|---:|---:|---:|---:|---:|
| No shedding | P0 | 3,598 | 3,600 | 0 | 0 | 100.06 |
| No shedding | P1 | 13,495 | 9,780 | 0 | 3,690 | 72.47 |
| No shedding | P2 | 107,980 | 79,989 | 0 | 27,891 | 74.08 |
| No shedding | P3 | 107,980 | 53,576 | 0 | 54,304 | 49.62 |
| With controller | P0 | 3,598 | 3,600 | 0 | 0 | 100.06 |
| With controller | P1 | 13,495 | 12,825 | 0 | 630 | 95.04 |
| With controller | P2 | 107,980 | 48,908 | 55,367 | 3,706 | 45.29 |
| With controller | P3 | 107,980 | 30,188 | 75,800 | 2,012 | 27.96 |

Reported P0 maximum latency:
- No shedding: 1,938 ms.
- With controller: 1,035 ms.

These are observed maximum values in the generated summary, not percentile latency measurements.

## 3. What the experiment demonstrates

- The gateway has separate queues for each priority.
- P0 uses a separate sender and Kinesis stream.
- Bulk traffic uses a shared stream.
- The controller changes the shedding level based on observed signals.
- The logs show escalation and recovery, including a premature step-down to L0 while the spike was still running (see [Results analysis](RESULTS_ANALYSIS.md)).
- P0 had zero reported loss in both runs. Its maximum latency was roughly 1 to 2 s during the spike in both runs, against roughly 15 to 45 ms at baseline. The gap between the two runs (1,938 ms versus 1,035 ms) comes from single runs and should not be read as an effect of the controller.
- Lower-priority admission is reduced at higher shedding levels.

## 4. Accounting limitations

The counters are not fully reconciled.

Examples:
- P0 reports 3,600 delivered from 3,598 generated.
- No-shed P1 has a 25-record difference between generated-minus-delivered and reported loss.
- No-shed P2 has a 100-record difference.
- No-shed P3 has a 100-record difference.
- Controller-enabled P1 has a 40-record difference.
- Controller-enabled P2 differs by one record.
- Controller-enabled P3 differs by 20 records.

Potential contributors include counter update paths, retry accounting and sender threads that may still have queued or in-flight work when reporting ends.

Do not interpret the counters as proof of exactly-once delivery or fully measured loss.

## 5. Controller signal interpretation

The throttle ratio is calculated from failed records returned by Kinesis `PutRecords` divided by attempted records during the reporting interval.

It is not a direct measurement of queue saturation.

The controller also uses bulk queue occupancy. Production control should additionally observe consumer lag, storage latency, memory pressure and P0 end-to-end latency.

## 6. Scope limitations

The current PoC:
- Uses a small synthetic workload.
- Uses one shard per Kinesis stream.
- Does not demonstrate 500,000 metrics/sec.
- Does not implement an OpenTelemetry Collector deployment.
- Does not implement downstream Kinesis consumers.
- Does not archive stream records to S3.
- Does not implement durable replay or a dead-letter pipeline.
- Does not implement production autoscaling.
- Does not validate OOM prevention under a production workload.
- Does not demonstrate P0 delivery during an actual downstream storage outage.

The S3 bucket and SNS topic are provisioned but are not currently connected to the event-delivery path.

## 7. Correct interpretation

The experiment is functional evidence for priority-aware admission control, separate P0/bulk ingestion lanes and a basic feedback controller.

It is not a production capacity benchmark and does not prove the 500k/sec requirement.

## 8. Next validation work

A production validation campaign must measure throughput, bytes/sec, P0 latency, queue growth, memory, consumer lag, storage errors, loss, retry behavior and recovery under controlled failure injection.

See also: [Results analysis](RESULTS_ANALYSIS.md) for the controller findings.
