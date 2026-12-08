# Architecture and implementation notes

## Current implemented data path

1. The Python gateway generates records with a UUID event ID, timestamp and a small payload.
2. Each priority has its own bounded in-memory `queue.Queue`.
3. The gateway reads `/obsp/shed_level` from SSM every two seconds in controller-enabled mode. If an SSM read fails, it retains the last known level.
4. The admission ladder intentionally rejects a fraction of lower-priority records at higher shed levels.
5. A dedicated sender batches P0 records to `obsp-p0-stream`.
6. A bulk sender forms batches from P1, P2 and P3 queues in strict priority order and writes them to `obsp-bulk-stream`.
7. The reporter emits per-second deltas to CSV and writes a local `signals.json` file.
8. The separate controller reads that file, applies escalation/recovery thresholds and writes the selected level to SSM.

## Controller behavior

The current controller considers the system hot when either:

- `throttle_ratio > 0.05`, where throttle ratio is failed records divided by attempted records in the reporting interval; or
- bulk queue fill is greater than `0.40`.

It considers the system calm when both:

- `throttle_ratio <= 0.01`; and
- bulk queue fill is less than `0.10`.

Escalation is limited by a five-second minimum interval. Recovery requires a sustained calm interval, initially 20 seconds. If the controller recovers and then has to escalate again within 45 seconds, it increases the recovery wait using a flap counter, up to a 160-second calm interval. The controller resets the SSM parameter to level 0 when it exits.

## Queue and stream isolation

P0 has its own local queue, sender thread and Kinesis stream. Bulk priorities have separate local queues but share one Kinesis stream and sender thread. This provides a useful PoC isolation boundary for P0 versus bulk, but P1/P2/P3 are not independently isolated at the AWS stream or consumer layer.

The bulk sender prioritizes queue draining order, but this is not a hard end-to-end latency or fairness guarantee. A production design should consider separate streams or partitions/consumers for additional service classes if P1 must have stronger guarantees than P2/P3.

## Current infrastructure

Terraform provisions two one-shard Kinesis streams, a private S3 bucket, S3 public-access blocking, an SSM parameter and an SNS topic. An SNS email subscription is optional and depends on `alert_email`.

The current PoC sends records only to Kinesis. It does not currently consume the streams, archive records to S3, publish alarms to SNS, or export metrics to AMP/Grafana.

## Proposed next-stage production architecture

The following is a target design, not a claim about what is already deployed:

- OpenTelemetry SDKs/agents or collectors receive application telemetry.
- A memory-limited collector tier applies batching, validation and priority classification.
- P0 is sent to a dedicated durable ingestion lane and independent consumer path.
- P1/P2/P3 are sent to one or more bulk lanes with bounded buffering and policy-driven sampling/downsampling.
- CloudWatch/Kinesis metrics feed a controller (for example, Lambda or a service) that changes a centrally stored policy.
- Consumers use idempotency keys and bounded retries; poison messages go to a dead-letter path.
- S3 is used for durable archival/replay, with lifecycle policies.
- AMP/Grafana or an equivalent backend provides query and dashboards.
- Capacity is validated through staged load tests and shard/consumer scaling calculations.

This target architecture requires additional implementation and testing before it can be represented as deployed.
