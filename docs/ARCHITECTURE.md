# System Architecture — Self-Protecting Observability Pipeline

## 1. Objective

Design a telemetry ingestion and processing system targeting 500,000 metrics per second.

The system must preserve critical P0 alerts during downstream outages, reduce lower-priority traffic during storage saturation, bound memory consumption and recover without causing cascading failures.

The architecture distinguishes the currently implemented PoC from the proposed production design.

## 2. Requirements

### Functional requirements

1. Accept telemetry from multiple applications and services.
2. Classify records into P0, P1, P2 and P3 priorities.
3. Isolate critical telemetry from bulk traffic.
4. Adapt sampling and shedding policies to downstream pressure.
5. Retain critical events during downstream processing outages.
6. Resume normal processing gradually after recovery.

### Non-functional requirements

- Bounded memory and queue capacity.
- Horizontal scalability.
- Backpressure propagation.
- Failure isolation between priority lanes.
- Observable queue, retry, drop and latency metrics.
- Controlled recovery and protection against oscillation.
- Explicit capacity and retention planning.

## 3. Proposed production architecture

### 3.1 Telemetry collection

Applications emit metrics and events through OpenTelemetry SDKs or agents.

An OpenTelemetry Collector tier receives telemetry and performs:
- Protocol ingestion.
- Validation and normalization.
- Resource and attribute enrichment.
- Priority classification.
- Batching and bounded buffering.

Collectors must have explicit memory limits and queue limits. They must not use unbounded in-memory buffers.

### 3.2 Priority classification

Telemetry is classified into four service classes:

| Class | Example | Policy under pressure |
|---|---|---|
| P0 | Critical service failure, security or availability alert | Protected from bulk shedding |
| P1 | Important service health and operational signals | Retain preferentially |
| P2 | Standard performance and utilization metrics | Sample or downsample |
| P3 | Debug, verbose and high-cardinality telemetry | Shed aggressively |

Classification should use trusted application metadata, configured rules and validated attributes. A producer must not be able to arbitrarily label all traffic as P0.

### 3.3 Independent ingestion lanes

P0 uses a dedicated ingestion stream and independent consumer capacity.

P1/P2/P3 use a bulk ingestion lane. The production design may separate these further if P1 requires stronger isolation.

The P0 path must not depend on bulk queue capacity, bulk consumer concurrency or bulk storage processing.

The PoC already demonstrates separate P0 and bulk Kinesis streams. It does not yet implement independent downstream consumers.

### 3.4 Backpressure and bounded buffering

Each collector and processing component uses bounded queues.

When a queue approaches its configured high-water mark:
1. Emit queue utilization and enqueue-latency signals.
2. Reduce batch admission or apply backpressure to upstream producers where supported.
3. Apply priority-aware sampling and shedding.
4. Reject or drop lower-priority traffic according to explicit policy when capacity is exhausted.
5. Preserve P0 through its independent reserved path.

Queue limits must be sized using measured record sizes, processing time and acceptable buffering duration.

A queue is a temporary shock absorber, not a substitute for downstream capacity.

### 3.5 Downstream processing and archival

Proposed processing flow:

- P0 stream -> independent P0 consumer -> alerting and durable retention.
- Bulk stream -> bulk consumer -> filtering, aggregation and downsampling -> object storage or metrics backend.

S3 is a proposed archival destination. The current PoC provisions an S3 bucket but does not write stream records to it.

Consumers should use idempotent processing, bounded retries and replay-safe checkpoints. Failed records must not be silently discarded.

### 3.6 Feedback controller

The controller observes:
- Queue occupancy and queue age.
- Kinesis write throttling.
- Consumer lag.
- Storage write latency and errors.
- Memory utilization and collector pressure.
- P0 delivery latency and error rate.

It calculates a desired shedding level and publishes a policy to collectors.

The controller should use hysteresis, minimum dwell times and gradual recovery to avoid rapid oscillation.

P0 protection must be enforced in the data path itself. It must not rely solely on the controller being healthy.

### 3.7 Horizontal scaling and self-protection

Collectors and consumers should scale based on a combination of:
- Incoming records/sec and bytes/sec.
- Queue depth and oldest-message age.
- Consumer lag.
- CPU and memory.
- Downstream throughput and throttling.

Autoscaling must account for startup time and downstream limits. Scaling consumers faster than storage can accept data will not resolve a storage bottleneck.

Memory limits, queue limits, load shedding and process isolation prevent one overloaded component from exhausting resources across the pipeline.

## 4. Backpressure policy

The proposed degradation order is:

1. P3: aggressive sampling or dropping.
2. P2: downsampling and aggregation.
3. P1: retain preferentially; reduce only under severe pressure according to policy.
4. P0: retain through independent reserved capacity and durable buffering.

The current PoC uses a simplified admission ladder:

| Level | P0 kept | P1 kept | P2 kept | P3 kept |
|---:|---:|---:|---:|---:|
| 0 | 100% | 100% | 100% | 100% |
| 1 | 100% | 100% | 50% | 0% |
| 2 | 100% | 100% | 10% | 0% |
| 3 | 100% | 100% | 0% | 0% |
| 4 | 100% | 50% | 0% | 0% |

This is an admission-control demonstration, not a production sampling algorithm.

## 5. Failure isolation

The architecture uses multiple protection boundaries:

- Dedicated P0 queue and ingestion stream.
- Independent P0 consumer capacity.
- Bounded queues at each processing stage.
- Separate bulk processing capacity.
- Explicit retry limits and dead-letter handling.
- Storage retention and replay strategy.
- Resource limits and horizontal scaling.

The P0 path still requires a defined retention and alert-delivery strategy if its own downstream dependency fails. No architecture can promise delivery through an indefinitely unavailable destination without sufficient durable capacity.

## 6. Current PoC implementation

Implemented:
- Python synthetic telemetry generator and gateway.
- Bounded queues for each priority.
- Separate P0 and bulk sender threads.
- Separate Kinesis streams.
- SSM shedding-level parameter.
- Python controller with escalation and recovery.
- CSV, signal, log and plot artifacts.

Not implemented:
- OpenTelemetry Collector deployment.
- Production priority classification.
- Independent downstream consumers.
- S3 event archival.
- Storage-health-driven controller.
- AMP/Grafana dashboards.
- EKS/KEDA-based autoscaling.
- 500k/sec capacity validation.

## 7. Architecture trade-offs

| Decision | Benefit | Trade-off |
|---|---|---|
| Dedicated P0 lane | Protects critical traffic from bulk congestion | Reserved capacity can be underutilized |
| Bounded queues | Prevents unbounded memory growth | Requires explicit overflow policy |
| Adaptive sampling | Reduces storage and processing pressure | Some low-priority detail is lost |
| Durable streaming layer | Buffers temporary downstream outages | Adds cost, retention and operational complexity |
| Independent consumers | Limits failure propagation | More components and deployment complexity |
| Hysteresis controller | Reduces policy oscillation | Recovery may be slower |
| Horizontal scaling | Adds processing capacity | Cannot overcome a fixed downstream storage limit |

## 8. Key design principle

The system must degrade gracefully rather than fail catastrophically.

When capacity is insufficient, it should preserve critical signals, deliberately reduce lower-priority volume, maintain bounded memory and recover in a controlled manner.
