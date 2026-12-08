# Operations guide

## Prerequisites

- AWS CLI configured with access to the target account.
- Python 3 and the packages `boto3` and `matplotlib`.
- Terraform installed if provisioning or teardown is required.
- AWS permissions for Kinesis `PutRecords`, SSM `GetParameter`/`PutParameter`, and read access to stream summaries.

## Inspect the deployed resources

```bash
export AWS_REGION=ap-south-1
export AWS_DEFAULT_REGION=ap-south-1

aws kinesis describe-stream-summary --stream-name obsp-p0-stream
aws kinesis describe-stream-summary --stream-name obsp-bulk-stream
aws ssm get-parameter --name /obsp/shed_level --query 'Parameter.Value' --output text
aws s3 ls | grep obsp-demo
aws sns list-topics --query "Topics[?contains(TopicArn, 'obsp-p0-alerts')]"
```

## Existing PoC execution

The existing test has already been executed and its artifacts are under `results/`. To reproduce later:

```bash
cd ~/obs-pipeline
source ~/.obsp_env
export AWS_REGION=ap-south-1 AWS_DEFAULT_REGION=ap-south-1
./poc/run_demo.sh
```

The script runs a baseline and a controller-enabled test, creates CSV files and a plot, and resets the SSM shed level to zero.

## Review artifacts

```bash
cat results/summary.md
cat results/controller.log
tail -n 30 results/run.log
ls -lh results/
```

## Safety notes

- The controller's SSM parameter is shared state. Do not run multiple demos against the same parameter concurrently.
- The gateway retains its last known shed level if an SSM read fails. This is deliberate fail-safe behavior for this PoC, but stale policy can persist until reads recover.
- The demo resets the parameter to zero at the end. If a process is interrupted, verify and reset it manually if appropriate:

```bash
aws ssm put-parameter --name /obsp/shed_level --type String --value 0 --overwrite
```

- Do not run `terraform destroy` until the resources are no longer needed. The S3 bucket has `force_destroy = true`.
