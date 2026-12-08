# Failure Modes and Recovery Strategy

## 1. Design objective

The pipeline must degrade gracefully when ingestion, processing or storage capacity is constrained.

Critical P0 signals must remain isolated from bulk traffic. Memory use must remain bounded. Recovery must not create a second traffic spike.

## 2. Failure-mode matrix

| Failure | Detection | Protection | Recovery |
|---|---|---|---|
| Downstream storage unavailable | Write errors, latency, consumer lag | Durable stream retention; bounded retries; P0 isolation | Restore storage, replay retained records, ramp traffic gradually |
| Storage throttling | Rejected writes, rising lag | Reduce P3/P2 volume; backpressure producers | Increase storage capacity or reduce input; gradually restore sampling |
| Collector memory pressure | Memory utilization, queue occupancy, OOM events | Memory limits, bounded queues, batching limits | Shed low-priority traffic; restart unhealthy instances; scale horizontally |
| Traffic spike | Rate, queue growth and oldest-item age | Admission control, load shedding, autoscaling | Scale within downstream limits; recover policy gradually |
| Bulk consumer failure | Consumer lag and error rate | Independent P0 consumer; bounded retries | Restart consumer and replay from durable stream |
| P0 consumer failure | P0 lag and alert-delivery errors | Dedicated P0 stream, reserved consumer capacity and retention | Restore consumer and replay P0 records |
| Kinesis throttling | PutRecords failures and shard metrics | Partition-key distribution, batching, scaling and shedding | Adjust capacity and retry with bounded backoff |
| Controller unavailable | Stale policy timestamp or missing heartbeat | Safe default policy and local hard limits | Restore controller; reconcile policy; avoid abrupt recovery |
| SSM/configuration unavailable | Parameter read failures | Retain last known valid policy for a bounded period | Restore configuration access; validate and publish policy |
| Poison record | Repeated processing failure | Bounded retries and dead-letter handling | Inspect, correct or quarantine record; replay safely |

## 3. Downstream storage outage

1. Detect storage write failures and increasing consumer lag.
2. Keep P0 ingestion isolated from bulk processing.
3. Retain records in the durable ingestion layer within configured retention limits.
4. Stop unbounded retries and use bounded exponential backoff.
5. Shed or downsample P3 and P2 traffic.
6. Preserve P1 according to the configured criticality policy.
7. Alert operators when retention headroom is at risk.
8. When storage recovers, replay retained data at a controlled rate.

A durable stream only protects records within its configured retention and capacity. An outage longer than available retention requires an explicit loss or alternate-storage policy.

## 4. Memory pressure and OOM prevention

- Set memory limits for collectors and consumers.
- Bound every in-memory queue.
- Limit batch size and concurrent requests.
- Avoid copying large payloads unnecessarily.
- Monitor queue age as well as queue length.
- Shed low-priority traffic before memory exhaustion.
- Use external durable buffering for longer outages.
- Restart unhealthy instances through orchestration, while preserving replayable data.

A restart is not a data-retention strategy. Data must be recoverable from a durable source.

## 5. Adaptive shedding

The controller should use multiple signals rather than a single threshold.

Example signals:
- Queue utilization.
- Oldest queued record age.
- Consumer lag.
- Storage latency and error rate.
- Memory utilization.
- P0 end-to-end latency.

Use separate high and low thresholds, minimum dwell times and gradual recovery.

The controller must not be the only mechanism protecting P0. P0 isolation must exist independently in queues, streams, consumers and capacity allocation.

## 6. Recovery and anti-oscillation

When downstream health returns:
1. Verify storage health and consumer progress.
2. Reduce backlog at a controlled rate.
3. Keep low-priority sampling in place initially.
4. Lower the shedding level only after sustained healthy signals.
5. Monitor P0 latency and bulk lag during recovery.
6. Restore normal admission gradually.

This avoids immediately releasing all buffered traffic and overwhelming a recovering dependency.

## 7. Failure-injection test plan

The production design should be validated with controlled scenarios:

- Stop or throttle the archival destination.
- Introduce artificial storage latency.
- Increase incoming telemetry above processing capacity.
- Pause a bulk consumer.
- Pause the P0 consumer.
- Force a collector memory limit.
- Make the controller unavailable.
- Restore dependencies while backlog exists.

Measure:
- P0 delivery success and end-to-end latency.
- P1/P2/P3 retained, sampled and dropped counts.
- Queue occupancy and oldest-item age.
- Consumer lag and retry counts.
- Memory and CPU.
- Recovery time and backlog drain rate.

## 8. Current PoC coverage

The existing PoC exercises synthetic load, separate P0 and bulk streams, bounded local queues and controller-driven shedding.

It does not implement the complete storage outage, OOM, consumer failure, durable replay or 500k/sec failure-injection scenarios described above.
