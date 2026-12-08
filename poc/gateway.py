#!/usr/bin/env python3
"""obsp PoC: gateway + load generator with priority lanes, bounded queues and shed levels."""
import argparse, csv, json, os, queue, random, threading, time, uuid
import boto3
from botocore.config import Config

REGION = os.environ.get("AWS_REGION", "ap-south-1")
P0_STREAM = "obsp-p0-stream"
BULK_STREAM = "obsp-bulk-stream"
LEVEL_PARAM = "/obsp/shed_level"
PRIOS = ["P0", "P1", "P2", "P3"]
FIELDS = ["gen", "shed", "qdrop", "sent", "lost"]

# Degradation ladder: fraction of each priority admitted at each level.
KEEP = {
    0: {"P0": 1.0, "P1": 1.0, "P2": 1.0, "P3": 1.0},
    1: {"P0": 1.0, "P1": 1.0, "P2": 0.5, "P3": 0.0},
    2: {"P0": 1.0, "P1": 1.0, "P2": 0.1, "P3": 0.0},
    3: {"P0": 1.0, "P1": 1.0, "P2": 0.0, "P3": 0.0},
    4: {"P0": 1.0, "P1": 0.5, "P2": 0.0, "P3": 0.0},
}

# Load profile: (start_s, end_s, events/sec per priority)
PHASES = [
    (0, 30, {"P0": 20, "P1": 50, "P2": 200, "P3": 200}),
    (30, 120, {"P0": 20, "P1": 100, "P2": 1000, "P3": 1000}),
    (120, 10**6, {"P0": 20, "P1": 50, "P2": 200, "P3": 200}),
]

QMAX = {"P0": 2000, "P1": 5000, "P2": 5000, "P3": 5000}
Q = dict((p, queue.Queue(QMAX[p])) for p in PRIOS)
LOCK = threading.Lock()
C = dict((p, dict((f, 0) for f in FIELDS)) for p in PRIOS)
NET = {"att": 0, "fail": 0}
P0LAT = []
LEVEL = [0]


def bump(p, f, n=1):
    with LOCK:
        C[p][f] += n


def rates_at(el):
    for s, e, r in PHASES:
        if s <= el < e:
            return r
    return PHASES[-1][2]


def make_record():
    body = json.dumps({"id": uuid.uuid4().hex, "ts": time.time(), "msg": "x" * 120}).encode()
    return {"Data": body, "PartitionKey": uuid.uuid4().hex[:8]}


def put(kin, stream, items):
    """items = [(record, t_gen, prio)]. Returns (ok_items, failed_items)."""
    try:
        resp = kin.put_records(StreamName=stream, Records=[it[0] for it in items])
    except Exception:
        return [], items
    ok, bad = [], []
    for it, res in zip(items, resp["Records"]):
        (bad if "ErrorCode" in res else ok).append(it)
    return ok, bad


def generator(stop, t0, duration):
    acc = dict((p, 0.0) for p in PRIOS)
    tick = 0.1
    nxt = time.time()
    while not stop.is_set():
        el = time.time() - t0
        if el >= duration:
            stop.set()
            break
        rates = rates_at(el)
        keep = KEEP[LEVEL[0]]
        for p in PRIOS:
            acc[p] += rates[p] * tick
            n = int(acc[p])
            acc[p] -= n
            for _ in range(n):
                bump(p, "gen")
                if random.random() >= keep[p]:
                    bump(p, "shed")
                    continue
                try:
                    Q[p].put_nowait((make_record(), time.time(), p))
                except queue.Full:
                    bump(p, "qdrop")
        nxt += tick
        time.sleep(max(0, nxt - time.time()))


def p0_sender(stop):
    kin = boto3.client("kinesis", region_name=REGION, config=Config(retries={"max_attempts": 2}))
    while not (stop.is_set() and Q["P0"].empty()):
        try:
            items = [Q["P0"].get(timeout=0.1)]
        except queue.Empty:
            continue
        while len(items) < 100:
            try:
                items.append(Q["P0"].get_nowait())
            except queue.Empty:
                break
        pending = items
        for attempt in range(6):
            ok, pending = put(kin, P0_STREAM, pending)
            now = time.time()
            with LOCK:
                for it in ok:
                    C["P0"]["sent"] += 1
                    P0LAT.append(now - it[1])
            if not pending:
                break
            time.sleep(0.1 * (attempt + 1))
        for _ in pending:
            bump("P0", "lost")


def bulk_sender(stop):
    kin = boto3.client("kinesis", region_name=REGION, config=Config(retries={"max_attempts": 2}))
    while not stop.is_set():
        batch = []
        for p in ("P1", "P2", "P3"):          # strict priority order inside the bulk lane
            while len(batch) < 500:
                try:
                    batch.append(Q[p].get_nowait())
                except queue.Empty:
                    break
        if not batch:
            time.sleep(0.02)
            continue
        ok, bad = put(kin, BULK_STREAM, batch)
        with LOCK:
            NET["att"] += len(batch)
            NET["fail"] += len(bad)
        for it in ok:
            bump(it[2], "sent")
        if bad:
            time.sleep(0.05)
            ok2, bad2 = put(kin, BULK_STREAM, bad)
            for it in ok2:
                bump(it[2], "sent")
            for it in bad2:
                bump(it[2], "lost")


def level_poller(stop):
    ssm = boto3.client("ssm", region_name=REGION)
    while not stop.is_set():
        try:
            LEVEL[0] = int(ssm.get_parameter(Name=LEVEL_PARAM)["Parameter"]["Value"])
        except Exception:
            pass  # fail safe: keep the last known level
        stop.wait(2)


def reporter(stop, t0, out):
    sig = os.path.join(os.path.dirname(os.path.abspath(out)), "signals.json")
    cols = ["t", "level"] + ["%s_%s" % (p, f) for p in PRIOS for f in FIELDS] + \
           ["bulk_queue_fill", "throttle_ratio", "p0_lat_ms_max"]
    with LOCK:
        prev = dict((p, dict(C[p])) for p in PRIOS)
        net_prev = dict(NET)
    with open(out, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        while True:
            time.sleep(1)
            done = stop.is_set()
            with LOCK:
                snap = dict((p, dict(C[p])) for p in PRIOS)
                net = dict(NET)
                lat = P0LAT[:]
                del P0LAT[:]
            row = [round(time.time() - t0, 1), LEVEL[0]]
            for p in PRIOS:
                for f in FIELDS:
                    row.append(snap[p][f] - prev[p][f])
            att = net["att"] - net_prev["att"]
            fail = net["fail"] - net_prev["fail"]
            ratio = (float(fail) / att) if att else 0.0
            fill = sum(Q[p].qsize() for p in ("P1", "P2", "P3")) / 15000.0
            row += [round(fill, 3), round(ratio, 3), round(max(lat) * 1000, 1) if lat else 0]
            w.writerow(row)
            fh.flush()
            tmp = sig + ".tmp"
            with open(tmp, "w") as f:
                json.dump({"wall": time.time(), "throttle_ratio": ratio, "queue_fill": fill,
                           "level": LEVEL[0], "done": done}, f)
            os.replace(tmp, sig)
            print("t=%5.1f level=%d P0 sent=%d | bulk sent=%d shed=%d lost=%d qfill=%.2f thr=%.2f" % (
                row[0], LEVEL[0], row[2 + 3],
                sum(row[2 + i * 5 + 3] for i in (1, 2, 3)),
                sum(row[2 + i * 5 + 1] for i in (1, 2, 3)),
                sum(row[2 + i * 5 + 4] for i in (1, 2, 3)), fill, ratio))
            prev, net_prev = snap, net
            if done:
                break


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["shed", "noshed"], default="shed")
    ap.add_argument("--out", required=True)
    ap.add_argument("--duration", type=int, default=180)
    a = ap.parse_args()

    stop = threading.Event()
    t0 = time.time()
    threads = [
        threading.Thread(target=generator, args=(stop, t0, a.duration)),
        threading.Thread(target=p0_sender, args=(stop,)),
        threading.Thread(target=bulk_sender, args=(stop,)),
    ]
    if a.mode == "shed":
        threads.append(threading.Thread(target=level_poller, args=(stop,)))
    for t in threads:
        t.daemon = True
        t.start()
    reporter(stop, t0, a.out)
    for t in threads[:2]:
        t.join(timeout=15)
    print("run complete: mode=%s out=%s" % (a.mode, a.out))


if __name__ == "__main__":
    main()
