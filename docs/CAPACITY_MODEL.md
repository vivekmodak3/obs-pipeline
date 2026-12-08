# Capacity Model — 500,000 Metrics/Second

## 1. Purpose

This document provides an initial sizing model for the 500,000 records/sec design target.

These calculations are illustrative. They are not measured benchmark results and must be validated using representative telemetry payloads and load tests.

## 2. Input assumptions

Baseline assumptions:

- Target rate: 500,000 records/sec.
- Illustrative average serialized record size: 1 KB (1,000 bytes).
- Continuous ingestion: 24 hours/day.
- No compression or downsampling included in raw-volume calculation.

## 3. Raw ingestion volume

At 500,000 records/sec:

- Records per minute: 30 million.
- Records per hour: 1.8 billion.
- Records per day: 43.2 billion.

At 1 KB per record:

- Approximate ingress bandwidth: 500 MB/sec.
- Approximate daily raw volume: 43.2 TB/day.

Actual volume changes linearly with average record size.

| Average record size | Approximate ingress | Approximate daily raw volume |
|---:|---:|---:|
| 250 bytes | 125 MB/sec | 10.8 TB |
| 500 bytes | 250 MB/sec | 21.6 TB |
| 1 KB | 500 MB/sec | 43.2 TB |
| 2 KB | 1 GB/sec | 86.4 TB |

These figures exclude protocol overhead, replication, indexes, metadata and retained copies.

## 4. Kinesis planning example

For provisioned Kinesis Data Streams, a shard has write limits that include approximately 1 MB/sec and 1,000 records/sec.

At 500,000 records/sec, a simple record-rate lower bound is 500 shards if traffic is evenly distributed.

At an average record size of 1 KB, the byte-rate estimate also reaches approximately 500 MB/sec, implying a similar 500-shard lower bound by write bandwidth.

This is only a theoretical starting point. Production planning must include:
- Headroom for bursts and uneven partition-key distribution.
- P0 reserved capacity.
- Per-shard throttling.
- Producer batching and retry behavior.
- Service quotas and account-level limits.
- Consumer read capacity and processing cost.

Do not interpret 500 shards as a final recommendation or a tested configuration.

## 5. Queue sizing

For a queue intended to absorb a temporary downstream outage:

Queue capacity = incoming records/sec × tolerated buffering duration.

At 500,000 records/sec:
- 1 second of buffering = 500,000 records.
- 5 seconds of buffering = 2.5 million records.
- 10 seconds of buffering = 5 million records.

Memory usage must include the in-memory representation, object overhead, batching and concurrent processing—not only serialized payload size.

For this reason, durable external buffering is preferable to attempting to retain large outage backlogs entirely in collector memory.

## 6. Priority-aware capacity

Capacity must be reserved for P0 independently of the bulk lane.

The P0 reservation should be derived from measured or agreed critical-event volume, burst rate and retention requirements.

Bulk capacity should be sized for the expected P1/P2/P3 mix. Under pressure:
- Drop or sample P3 first.
- Downsample or aggregate P2.
- Retain P1 preferentially.
- Preserve P0 through its independent path.

A P0 traffic surge must also have a defined admission and escalation policy; a separate lane does not create infinite capacity.

## 7. Storage and retention

Raw daily volume at the illustrative baseline is 43.2 TB/day.

Storage planning must account for:
- Compression ratio measured on representative data.
- Sampling and aggregation reduction.
- Retention duration.
- Replication and durability requirements.
- Query/index overhead.
- Replay and backfill capacity.
- Lifecycle transitions and deletion policies.

Do not assume compression or downsampling ratios without measurement.

## 8. Validation plan

Before claiming 500k/sec capacity:
1. Capture representative payload sizes and priority distribution.
2. Establish a baseline with no downstream bottleneck.
3. Increase load in controlled stages.
4. Measure records/sec and bytes/sec at each stage.
5. Measure P0 latency and delivery during bulk saturation.
6. Inject storage latency, throttling and consumer failures.
7. Measure queue growth, memory and recovery time.
8. Validate partition-key distribution and shard utilization.
9. Record cost and retention impact.
10. Repeat tests after tuning and document the measured results.

## 9. Current evidence

The existing PoC uses a small synthetic workload and one shard per stream. It does not validate the 500,000 records/sec target.

The current experiment is evidence of basic priority-aware shedding and controller behavior only.
