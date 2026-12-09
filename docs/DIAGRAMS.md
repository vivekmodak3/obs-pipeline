# Diagrams

Rendered from the `.mmd` sources in this folder. Blue means built and tested in the PoC. Dashed orange means proposed.

## 1. Architecture: built versus proposed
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

## 2. Controller loop, including the proposed fix
The fix addresses the premature step-down found in [Results analysis](RESULTS_ANALYSIS.md).

```mermaid
flowchart TD
    S["Read signals<br/>every 1 s"] --> F{"Signal missing<br/>or older than 10 s?"}
    F -->|"yes"| H1["Hold current level<br/>fail safe"]
    F -->|"no"| HOT{"Hot?<br/>throttle above 5%<br/>or queue fill above 40%"}
    HOT -->|"yes"| UP["Escalate one level<br/>at most every 5 s"]
    HOT -->|"no"| CALM{"Calm for<br/>20 s x 2^flaps?"}
    CALM -->|"no"| H2["Hold"]
    CALM -->|"yes"| FF{"PROPOSED FIX<br/>offered load x next-level admit fraction<br/>below 80% of lane capacity?"}
    FF -->|"yes"| DOWN["Step down one level"]
    FF -->|"no"| H3["Hold<br/>spike is still running"]

    classDef proposed fill:#ffffff,stroke:#b87920,color:#321,stroke-dasharray: 5 3;
    class FF,H3 proposed;
```

## 3. Backpressure sequence (proposed production flow)
```mermaid
sequenceDiagram
    autonumber
    participant App as Telemetry Producers
    participant Collector as Collector / Gateway
    participant P0 as P0 Lane
    participant Bulk as Bulk Lane
    participant Store as Downstream Storage
    participant Monitor as Monitoring Signals
    participant Controller as Policy Controller

    App->>Collector: Emit telemetry
    Collector->>Collector: Classify P0 / P1 / P2 / P3
    Collector->>Collector: Enforce bounded queues and memory limits
    Collector->>P0: Route critical P0 records
    Collector->>Bulk: Route P1 / P2 / P3 records
    P0->>Store: Independent P0 processing and delivery
    Bulk->>Store: Bulk processing and archival

    Store-->>Monitor: Latency, errors and capacity
    P0-->>Monitor: P0 lag and delivery latency
    Bulk-->>Monitor: Consumer lag and retry rate
    Collector-->>Monitor: Queue occupancy, age and memory
    Monitor->>Controller: Publish pressure signals

    alt Storage healthy
        Controller->>Collector: Maintain normal admission policy
    else Storage saturated or unavailable
        Controller->>Collector: Increase shedding level
        Collector->>Collector: Shed P3 first
        Collector->>Collector: Downsample or aggregate P2
        Collector->>Collector: Retain P1 preferentially
        Note over P0,Store: P0 remains on its independent reserved path
    end

    opt Bulk consumer cannot keep up
        Bulk->>Bulk: Apply bounded retries and backpressure
        Bulk->>Bulk: Retain backlog in durable stream within retention
    end

    opt Storage recovers
        Store-->>Monitor: Healthy latency and write success
        Monitor->>Controller: Sustained healthy signals
        Controller->>Collector: Gradually reduce shedding
        Bulk->>Store: Drain backlog at controlled rate
    end
```
