#!/usr/bin/env python3
"""obsp PoC: backpressure controller with hysteresis. Production equivalent: Lambda + CloudWatch alarms."""
import json, os, time
import boto3

REGION = os.environ.get("AWS_REGION", "ap-south-1")
LEVEL_PARAM = "/obsp/shed_level"
SIG = os.path.expanduser("~/obs-pipeline/results/signals.json")
MAX_LEVEL = 4
ssm = boto3.client("ssm", region_name=REGION)


def set_level(lv):
    ssm.put_parameter(Name=LEVEL_PARAM, Value=str(lv), Type="String", Overwrite=True)


def log(msg):
    print("%s %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


level, calm, flaps = 0, 0, 0
last_change, last_down = 0.0, 0.0
set_level(0)
log("controller started, level=0")

while True:
    time.sleep(1)
    try:
        with open(SIG) as f:
            s = json.load(f)
    except Exception:
        continue                      # no signal: hold the current level (fail safe)
    if s.get("done"):
        break
    now = time.time()
    if now - s["wall"] > 10:
        continue                      # stale signal: hold the current level
    hot = s["throttle_ratio"] > 0.05 or s["queue_fill"] > 0.40
    calm_now = s["throttle_ratio"] <= 0.01 and s["queue_fill"] < 0.10
    if hot:
        calm = 0
        if level < MAX_LEVEL and now - last_change >= 5:
            if last_down and now - last_down < 45:
                flaps = min(flaps + 1, 3)    # we stepped down too early: wait longer next time
            level += 1
            last_change = now
            set_level(level)
            log("ESCALATE -> L%d (throttle=%.2f qfill=%.2f flaps=%d)" % (level, s["throttle_ratio"], s["queue_fill"], flaps))
    elif calm_now:
        calm += 1
        need = 20 * (2 ** flaps)
        if level > 0 and calm >= need:
            level -= 1
            calm = 0
            last_change = last_down = now
            set_level(level)
            log("RECOVER  -> L%d (calm for %ds)" % (level, need))
    else:
        calm = 0

set_level(0)
log("run finished, level reset to 0")
