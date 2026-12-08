# ADR 0001: Priority lanes and controlled shedding

- **Status:** Accepted for the proof of concept
- **Date:** 2026-12-08

## Context

The challenge is to design an observability ingestion path that remains useful under backpressure. Critical P0 telemetry should be protected from bulk P1/P2/P3 traffic, while lower-priority traffic can be intentionally reduced when the ingestion path is congested.

## Decision

For the PoC:

1. Give P0 its own bounded in-memory queue, sender thread and Kinesis stream.
2. Place P1, P2 and P3 in separate bounded local queues but send them through one bulk sender to a shared Kinesis stream.
3. Store the current degradation level in SSM Parameter Store.
4. Let a separate Python controller observe local signal data and update the SSM parameter.
5. Use a degradation ladder that preserves P0, then reduces P3 and P2 before reducing P1.
6. Use hysteresis: distinct hot/calm thresholds, a minimum escalation interval and progressively longer recovery intervals after flapping.

## Consequences

### Positive

- P0 has a separate stream and sender path from bulk traffic.
- The PoC demonstrates dynamic policy changes without restarting the gateway.
- Bounded queues prevent unbounded in-process queue growth.
- The baseline and controller-enabled runs produce artifacts for review.

### Trade-offs and limitations

- P1/P2/P3 still share one Kinesis stream and sender.
- Controller signals are written to a local file, so this is a single-host PoC rather than a distributed controller architecture.
- SSM polling introduces up to approximately two seconds of policy propagation delay, excluding API latency.
- The current counters are not fully reconciled.
- One shard per stream and the synthetic test do not establish 500k/sec capacity.
- S3 and SNS are provisioned but are not yet wired into the event path.

## Future decisions

A production design should evaluate independent durable P0 buffering, consumer isolation, idempotent processing, dead-letter handling, CloudWatch-driven control, OpenTelemetry collectors, archival/replay, and measured capacity sizing.
