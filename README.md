# Self-Protecting Observability Pipeline

> **At a glance.** An AWS proof of concept (two Kinesis lanes, bounded gateway queues, a hysteresis controller) plus a proposed production design for 500,000 records/s. In a single 180 s test with a 5x spike, P0 lost nothing in either run. Unintentional loss across P1 to P3 fell from 85,885 to 6,348 records, at the cost of deliberately shedding 131,167 low-priority records. The data also exposed a controller flaw (premature recovery), documented in [Results analysis](docs/RESULTS_ANALYSIS.md). This does **not** demonstrate 500,000 records/s.

## Challenge 3 — 500,000 Metrics/Second Under Backpressure

### 1. Problem statement

Design a self-protecting observability pipeline capable of handling a target ingestion rate of 500,000 metrics per second while remaining resilient to downstream storage failures, traffic spikes and resource saturation.

The system must:

- Preserve critical P0 alerts when downstream systems are unavailable.
- Dynamically shed or downsample lower-priority telemetry when storage is saturated.
- Apply bounded buffering and backpressure to prevent unbounded memory growth.
- Avoid cascading OOM failures across collectors and processing components.
- Recover safely when downstream capacity becomes available.
- Scale horizontally to meet the target ingestion workload.

This repository contains an AWS-backed functional proof of concept and a proposed production architecture addressing these requirements.

### 2. Solution overview

The design separates telemetry into priority classes:

| Priority | Purpose | Proposed handling |
|---|---|---|
| P0 | Critical alerts and high-severity signals | Dedicated ingestion and processing path; protected from bulk shedding |
| P1 | High-value operational telemetry | Retain preferentially |
| P2 | Standard operational metrics | Adaptive sampling/downsampling under pressure |
| P3 | Low-value or verbose telemetry | First candidate for aggressive sampling or shedding |

The central design principle is to protect critical signals while degrading non-critical telemetry in a controlled manner.

### 3. Architecture

The production design uses:

- OpenTelemetry SDKs and collectors for telemetry ingestion.
- Priority classification and bounded queues at the collection layer.
- Independent P0 and bulk ingestion lanes.
- Kinesis Data Streams as a proposed durable streaming layer.
- Downstream consumers for processing and archival.
- S3 or an equivalent object store for durable telemetry archival.
- A feedback controller driven by queue pressure, throttling and storage health.
- Adaptive sampling, downsampling and shedding policies.
- Horizontal scaling and explicit memory limits.

Blue means built and tested in the PoC. Dashed orange means proposed.

```mermaid
flowchart LR
    APP["Apps and agents<br/>OTel SDK"] --> GW

    subgraph BUILT["BUILT AND TESTED in the PoC"]
        GW["Gateway<br/>classify P0 to P3<br/>bounded queue per priority<br/>apply shed level"]
        P0S[("P0 stream<br/>own shard")]
        BKS[("Bulk stream<br/>P1, P2, P3")]
        CTRL["Controller<br/>hysteresis"]
        SSM["Shed level<br/>SSM parameter"]
    end

    subgraph PROPOSED["PROPOSED for production, not built"]
        P0C["P0 consumer<br/>alert evaluator"]
        PAGE["Paging"]
        BC["Bulk consumers<br/>aggregate, cap cardinality"]
        STORE[("Metrics, logs,<br/>S3 archive")]
    end

    GW -->|"P0 always admitted"| P0S
    GW -->|"P1 to P3 admitted<br/>according to level"| BKS
    GW -. "throttle ratio,<br/>queue fill" .-> CTRL
    CTRL --> SSM
    SSM -->|"gateway polls<br/>every 2 s"| GW

    P0S --> P0C --> PAGE
    BKS --> BC --> STORE
    STORE -. "saturation signals" .-> CTRL

    classDef built fill:#dceeff,stroke:#27649b,color:#123;
    classDef proposed fill:#ffffff,stroke:#b87920,color:#321,stroke-dasharray: 5 3;
    class GW,P0S,BKS,CTRL,SSM built;
    class P0C,PAGE,BC,STORE proposed;
```

See:
- [All diagrams, rendered](docs/DIAGRAMS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Architecture diagram](diagrams/architecture.mmd)
- [Backpressure sequence](diagrams/backpressure-sequence.mmd)
- [Failure modes](docs/FAILURE_MODES.md)
- [Capacity model](docs/CAPACITY_MODEL.md)

### 4. What is implemented in this repository

The current PoC implements a subset of the target design:

- Python synthetic telemetry generator and gateway.
- Separate bounded in-memory queues for P0, P1, P2 and P3.
- Dedicated P0 and bulk senders.
- Separate P0 and bulk Kinesis streams.
- SSM Parameter Store-based shedding level.
- A Python controller with escalation and recovery behavior.
- Baseline and controller-enabled experiment artifacts.

The PoC demonstrates priority-aware admission control and a basic feedback loop under a small synthetic workload.

### 5. What remains part of the proposed production design

The following are architectural extensions, not currently implemented end-to-end:

- OpenTelemetry Collector deployment and horizontal scaling.
- Production-grade priority classification and adaptive sampling.
- Independent downstream consumer and archival pipelines.
- S3 archival integration and lifecycle policies.
- Storage-health-aware control signals.
- CloudWatch-driven or service-based feedback controller.
- Automated scaling and recovery policies.
- Production dashboards, alerting and capacity validation.

See [Implementation roadmap](docs/IMPLEMENTATION_ROADMAP.md).

### 6. Experiment results and limitations

Existing experiment artifacts are preserved under `results/`.

The recorded experiment demonstrates controller state transitions and priority-aware shedding under the tested workload. It does not demonstrate 500,000 metrics/sec.

The generated/delivered/shed/lost counters also have documented reconciliation gaps. The results must therefore be interpreted as functional PoC evidence, not as a fully reconciled capacity benchmark.

**Single run per mode (180 s: 30 s baseline, 90 s at 5x P2/P3 load, 60 s baseline):**

| Metric | No shedding | With controller |
|---|---:|---:|
| P0 lost | 0 | 0 |
| P1 delivered | 72.5% | 95.0% |
| Unintentional loss, P1 to P3 | 85,885 | 6,348 |
| Intentional shed, P2 and P3 | 0 | 131,167 |
| Total bulk records delivered | 143,345 | 91,921 |

What this shows and what it does not:
- The controller turned random loss into chosen loss and protected P1. It did not increase throughput; total delivery fell by about 36%.
- **Flaw found in the data:** the controller stepped down to L0 while the spike was still running, saturation returned, and it then stayed at L2 through the baseline period. Cause: its signals measure admitted load, not offered load. Proposed fix is in [Controller loop](docs/DIAGRAMS.md).
- P0 latency rose to about 1 s during bulk throttling in both runs, so the lanes are not fully isolated in this single-process PoC.

See [Results analysis](docs/RESULTS_ANALYSIS.md) and [Results and limitations](docs/RESULTS_AND_LIMITATIONS.md).

### 7. Capacity considerations

At an illustrative average record size of 1 KB:

- 500,000 records/sec represents approximately 500 MB/sec of raw input.
- This is approximately 43.2 TB/day before compression, filtering or downsampling.

Actual capacity depends on record size, priority distribution, partition-key distribution, retention, compression, consumer throughput and service quotas.

See [Capacity model](docs/CAPACITY_MODEL.md).

### 8. Repository structure

```text
.
├── README.md
├── docs/
│   ├── ARCHITECTURE.md
│   ├── CAPACITY_MODEL.md
│   ├── DIAGRAMS.md
│   ├── FAILURE_MODES.md
│   ├── IMPLEMENTATION_ROADMAP.md
│   ├── OPERATIONS.md
│   ├── RESULTS_AND_LIMITATIONS.md
│   ├── RESULTS_ANALYSIS.md
│   ├── SUBMISSION_CHECKLIST.md
│   └── adr/
├── diagrams/
│   ├── architecture.mmd
│   ├── backpressure-sequence.mmd
│   └── controller-loop.mmd
├── infra/
│   └── terraform/
├── poc/
└── results/
```

### 9. Reproducing the existing PoC

The existing experiment has already been executed. Its artifacts are committed under `results/`. Re-running it is not required for reviewing this submission.

For reproducibility, see [Operations guide](docs/OPERATIONS.md).

### 10. Design goals and non-goals

**Design goals**
- Protect P0 telemetry.
- Bound memory usage.
- Degrade lower-priority traffic before critical traffic.
- Make backpressure observable and actionable.
- Recover gradually after downstream health returns.
- Scale horizontally and validate capacity empirically.

**Non-goals of the current PoC**
- Proving 500,000 metrics/sec.
- Providing exactly-once end-to-end delivery.
- Implementing a complete OpenTelemetry production platform.
- Demonstrating production-grade autoscaling or multi-region disaster recovery.

### 11. Teardown

**Status:** the AWS resources were destroyed after the experiment and nothing is running. Terraform recreates them in a few minutes.

The AWS resources used by the PoC are managed by Terraform under `infra/terraform`.

After reviewing and preserving any required AWS data, use the Terraform destroy plan and verify its contents before applying it. The S3 bucket has `force_destroy = true`; destroying the stack can permanently delete its objects.

The GitHub repository and committed source files are independent of AWS resource cleanup.
