# Submission checklist

- [x] Terraform infrastructure for separate P0 and bulk Kinesis streams.
- [x] Private S3 bucket with public access blocked.
- [x] SSM shed-level parameter.
- [x] SNS P0 alert topic (email subscription optional).
- [x] Python gateway with bounded priority queues and Kinesis `PutRecords`.
- [x] SSM policy polling and degradation ladder.
- [x] Hysteresis controller using local congestion signals.
- [x] Baseline and controller-enabled run artifacts.
- [x] Architecture, operations, ADR and limitations documentation.
- [ ] Reconcile generated/delivered/shed/lost counters before treating the summary as a quantitative benchmark.
- [ ] Implement and document a stream consumer and downstream processing path.
- [ ] Wire S3 archival and SNS notifications into the actual event path if required.
- [ ] Add production telemetry collection/visualization (for example, OpenTelemetry and AMP/Grafana).
- [ ] Perform controlled capacity testing and document measured throughput, latency, error rate and cost. Do not claim 500k/sec until measured.
