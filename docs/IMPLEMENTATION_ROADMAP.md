# Implementation Roadmap

## Purpose

This roadmap separates the current hiring-challenge proof of concept from the additional work required for a production-grade 500,000 metrics/sec pipeline.

## Stage 1 — Functional PoC (implemented)

- [x] Python synthetic telemetry generator.
- [x] Separate bounded in-memory queues for P0/P1/P2/P3.
- [x] Dedicated P0 sender and bulk sender.
- [x] Separate P0 and bulk Kinesis streams.
- [x] SSM shedding-level parameter.
- [x] Python feedback controller with escalation and recovery.
- [x] Baseline and controller-enabled run artifacts.
- [x] Initial architecture, operations and results documentation.

Evidence is stored under `results/`.

## Stage 2 — Challenge design documentation

- [x] Define P0/P1/P2/P3 handling policies.
- [x] Document independent P0 protection.
- [x] Document bounded queues and memory protection.
- [x] Document storage saturation and adaptive shedding.
- [x] Document recovery and anti-oscillation behavior.
- [x] Provide illustrative capacity assumptions.
- [x] Document failure modes and validation scenarios.
- [x] Distinguish implemented and proposed components.

## Stage 3 — Optional downstream implementation

Proposed, not deployed:

- [ ] Add independent Kinesis consumers for P0 and bulk.
- [ ] Archive records to separate S3 prefixes.
- [ ] Implement idempotent writes and replay-safe processing.
- [ ] Add bounded retries and dead-letter handling.
- [ ] Add retention and lifecycle policies.
- [ ] Add monitoring for consumer lag and archival failures.

Terraform can describe these resources as an optional deployment stage. It should not be applied merely to complete the design submission.

## Stage 4 — Production telemetry platform

Proposed:

- [ ] Deploy OpenTelemetry Collectors.
- [ ] Implement production priority classification.
- [ ] Add collector memory limits and persistent/bounded queues.
- [ ] Add adaptive sampling and aggregation.
- [ ] Add independent P0 processing and alert delivery.
- [ ] Integrate CloudWatch or equivalent operational signals.
- [ ] Add dashboards and alerting.
- [ ] Implement autoscaling based on lag, throughput and resource pressure.

## Stage 5 — Capacity and resilience validation

- [ ] Test representative record sizes and priority distributions.
- [ ] Validate 500k records/sec in controlled stages.
- [ ] Test downstream storage outage and throttling.
- [ ] Test collector memory pressure and OOM protection.
- [ ] Validate P0 latency during bulk saturation.
- [ ] Validate retention and replay behavior.
- [ ] Measure recovery time and backlog drain rate.
- [ ] Record cost and operational limits.

## Deployment status

The current repository contains a functional AWS-backed PoC and a production architecture proposal.

The optional downstream consumer and archival stages are design extensions. They are not deployed or claimed as implemented.

## Completion criteria

The design is ready for review when:
- The original challenge requirements are mapped to architecture components.
- Implemented and proposed functionality are clearly distinguished.
- Failure modes have detection, protection and recovery strategies.
- Capacity assumptions and limitations are explicit.
- Existing experiment evidence is preserved without unsupported throughput claims.
