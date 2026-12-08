# Hiring Challenge Submission Checklist

## Challenge requirements

- [x] Define the 500,000 metrics/sec target.
- [x] Describe priority classification and independent P0 protection.
- [x] Explain dynamic shedding and downsampling for lower priorities.
- [x] Explain bounded queues and memory protection.
- [x] Describe storage saturation and downstream outage handling.
- [x] Describe recovery and anti-oscillation behavior.
- [x] Include architecture and backpressure diagrams.
- [x] Document trade-offs and failure scenarios.
- [x] Include an illustrative capacity model.
- [x] Clearly distinguish implemented PoC from proposed production design.

## Current PoC evidence

- [x] Python telemetry gateway and synthetic load generator.
- [x] Bounded priority queues.
- [x] Separate P0 and bulk Kinesis streams.
- [x] SSM-controlled shedding levels.
- [x] Feedback controller with escalation and recovery.
- [x] Existing baseline and controller-enabled results.
- [x] Results and measurement limitations documented.

## Production work not yet implemented

- [ ] OpenTelemetry Collector deployment.
- [ ] Independent downstream consumers.
- [ ] S3 archival integration.
- [ ] Durable replay and dead-letter handling.
- [ ] Production dashboards and alerting.
- [ ] Autoscaling and memory-pressure validation.
- [ ] Controlled 500k/sec benchmark.
- [ ] Storage outage and recovery testing.

## Final review

- [ ] Check all Markdown links.
- [ ] Render and inspect Mermaid diagrams.
- [ ] Verify no credentials, account secrets or local state files are committed.
- [ ] Preserve existing experiment artifacts.
- [ ] Review Git diff.
- [ ] Commit and push final documentation.
- [ ] Verify the GitHub repository after push.

Do not claim 500,000 metrics/sec has been achieved until it has been measured.
