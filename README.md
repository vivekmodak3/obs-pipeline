# Self-Protecting Observability Pipeline

A practical AWS proof of concept for priority-aware telemetry ingestion and controlled degradation under backpressure.

**Region:** `ap-south-1` (Mumbai)  
**Repository:** `https://github.com/vivekmodak3/obs-pipeline`

## What this repository demonstrates

- Separate critical (`P0`) and bulk (`P1`–`P3`) telemetry lanes.
- Bounded in-process queues for each priority.
- A configurable degradation ladder controlled through AWS Systems Manager Parameter Store.
- A controller that raises the shedding level when Kinesis `PutRecords` failures or bulk queue occupancy indicate congestion, and recovers only after a sustained calm period.
- AWS Kinesis Data Streams as the ingestion destinations, with separate streams for P0 and bulk traffic.
- A baseline run compared with a controller-enabled run, with CSV results, a generated summary, controller log and plot.

This is a **functional PoC**, not a production-ready observability platform and not a benchmark proving 500,000 metrics/second. The 500k/sec figure is the design target motivating the challenge. The recorded test is a small-scale functional experiment using the current script's load profile and one-shard streams.

## Architecture

```mermaid
flowchart LR
    G[Python load generator / gateway]
    subgraph Local["PoC process"]
      Q0["Bounded P0 queue"]
      QB["Bounded P1 / P2 / P3 queues"]
      C["Backpressure controller"]
      S["SSM shed-level parameter"]
      R["CSV reporter and signals.json"]
    end
    K0[("Kinesis P0 stream")]
    KB[("Kinesis bulk stream")]
    G --> Q0
    G --> QB
    Q0 -->|P0 sender| K0
    QB -->|bulk sender; P1 then P2 then P3| KB
    C -->|read congestion signals| R
    C -->|write level 0-4| S
    S -->|poll every 2 seconds| G
    G --> R
```

The controller and gateway run as separate local Python processes. The gateway publishes records to Kinesis using `PutRecords`. The controller reads the gateway's local `results/signals.json` file and writes the current shedding level to Parameter Store. The gateway polls that parameter every two seconds.

## AWS resources currently provisioned

Terraform provisions the following resources in `ap-south-1`:

- `obsp-p0-stream` — dedicated P0 Kinesis Data Stream, provisioned mode, one shard.
- `obsp-bulk-stream` — shared P1/P2/P3 Kinesis Data Stream, provisioned mode, one shard.
- `obsp-demo-<account-id>` — private S3 bucket with public access blocked.
- `/obsp/shed_level` — SSM String parameter; initial value `0`.
- `obsp-p0-alerts` — SNS topic. An email subscription is created only if `alert_email` is configured.

The observed stream summaries showed both streams as `ACTIVE`, provisioned, with one open shard and 24-hour retention. `ConsumerCount: 0` means no enhanced-fan-out consumer was registered at the time of inspection; it does not establish whether standard polling consumers exist. No Kinesis consumer application is included in the current PoC.

## Priority and degradation policy

The gateway uses the following admission fractions:

| Level | P0 kept | P1 kept | P2 kept | P3 kept |
|---:|---:|---:|---:|---:|
| 0 | 100% | 100% | 100% | 100% |
| 1 | 100% | 100% | 50% | 0% |
| 2 | 100% | 100% | 10% | 0% |
| 3 | 100% | 100% | 0% | 0% |
| 4 | 100% | 50% | 0% | 0% |

P0 is routed to a separate stream and is not intentionally shed by this policy. P1, P2 and P3 share the bulk stream; the sender drains them in strict P1, then P2, then P3 order when forming batches.

## Recorded experiment

The latest recorded run is documented in [`results/summary.md`](results/summary.md), with supporting data in:

- `results/noshed.csv`
- `results/shed.csv`
- `results/controller.log`
- `results/run.log`
- `results/shedding_demo.png`

The controller log records escalation from level 0 to levels 1 and 2, recovery to level 0 after calm periods, and a second escalation. In the supplied summary, P0 reported 3,600 delivered records from 3,598 generated records in both runs; this counter mismatch must be treated as an accounting/measurement defect, not as delivery greater than 100% or proof of exactly-once delivery.

The summary also contains small discrepancies between generated, delivered, intentionally shed and lost counts for some priorities. Therefore, interpret the results as directional evidence that the controller changes admission behavior and that the P0 lane is isolated from bulk shedding—not as a fully reconciled loss-accounting benchmark. See [`docs/RESULTS_AND_LIMITATIONS.md`](docs/RESULTS_AND_LIMITATIONS.md).

## Repository map

```text
.
├── README.md
├── docs/
│   ├── ARCHITECTURE.md
│   ├── RESULTS_AND_LIMITATIONS.md
│   ├── OPERATIONS.md
│   └── adr/
│       └── 0001-priority-lanes-and-controlled-shedding.md
├── diagrams/
│   ├── architecture.mmd
│   └── backpressure-sequence.mmd
├── infra/terraform/
├── poc/
└── results/
```

## Run the existing PoC

The existing test has already been run and its outputs are committed under `results/`. The commands below are provided for reproducibility; running them again is not required to understand the current submission.

```bash
cd ~/obs-pipeline
source ~/.obsp_env
export AWS_REGION=ap-south-1 AWS_DEFAULT_REGION=ap-south-1
./poc/run_demo.sh
```

Prerequisites: Python 3, `boto3`, `matplotlib`, AWS credentials with Kinesis write and SSM read/write permissions, and the Terraform resources already applied.

## Important scope boundaries

- The current gateway/controller is a Python PoC, not an OpenTelemetry Collector deployment.
- The controller reads a local JSON signal file; it is not driven by CloudWatch alarms or a Lambda.
- S3 and SNS are provisioned but are not currently part of the gateway's event-delivery path.
- No AMP, Grafana, EKS, KEDA, Lambda consumer, Kinesis consumer, or S3 archival pipeline is implemented in this version.
- One shard per stream and the current generated load do not validate 500k metrics/sec.
- Kinesis delivery is not an exactly-once end-to-end guarantee. A production consumer should be idempotent and deduplicate using the event ID.

## Teardown

When finished with the AWS demo, destroy the Terraform-managed resources from the Terraform directory:

```bash
cd ~/obs-pipeline/infra/terraform
terraform destroy
```

Review the plan before confirming. The S3 bucket is configured with `force_destroy = true`; destroying the stack can delete objects in that bucket.
