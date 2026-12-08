#!/bin/bash
set -e
source ~/.obsp_env
cd ~/obs-pipeline/poc
mkdir -p ../results
aws ssm put-parameter --name /obsp/shed_level --value 0 --overwrite >/dev/null

echo "=== Run 1: NO shedding (baseline) ==="
python3 gateway.py --mode noshed --out ../results/noshed.csv
sleep 5

echo "=== Run 2: WITH controller ==="
rm -f ../results/signals.json
python3 controller.py > ../results/controller.log 2>&1 &
CPID=$!
python3 gateway.py --mode shed --out ../results/shed.csv
sleep 3
kill $CPID 2>/dev/null || true
aws ssm put-parameter --name /obsp/shed_level --value 0 --overwrite >/dev/null

python3 plot.py
echo "Done. See ~/obs-pipeline/results/"
