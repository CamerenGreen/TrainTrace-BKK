# TrainTrace AWS data pipeline

This adds an analytics dataset to the existing planner. The browser still computes routes locally; AWS credentials are never shipped to it. Data is derived from the repository network and remains estimated, not scraped operator fares or live arrivals.

Flow: existing route engine -> directed JSON matrix -> private raw S3 bucket -> S3-triggered Lambda parser -> Snappy Parquet in private processed S3 bucket -> Glue table -> Athena SQL.

The exporter includes both directions and excludes self trips. Counts derive from actual platform nodes, not an assumed 190 stations. Interchange platforms remain distinct. A single compact Parquet file is appropriate for this dataset; avoid thousands of tiny objects. Reuploads replace the current dataset, with previous S3 versions retained. Each event reads the current raw object. Conditional output writes prevent overlapping runs from overwriting a newer result; conflicts fail and use Lambda retries. Failed asynchronous events use Lambda's default retries; inspect its log group after upload.

## Local export and validation

Requires Node 22.18+, uv for Python checks. Run from the repository root outside OneDrive:

```powershell
node scripts/export-od.ts
uv run --with pyarrow==22.0.0 --with boto3==1.42.0 python aws/test_parser.py
npm ci
npm test
npm run build
```

## Deploy in us-east-2

Requires AWS CLI login, Docker and AWS SAM CLI. Select your AWS project at login. Do not run deployment against an unverified profile. Deployment creates IAM permissions, private S3 buckets, Lambda, ECR image storage, Glue catalog and Athena workgroup; AWS usage charges can apply. The workgroup limits each query to 100 MB scanned, not a total spending budget.

```powershell
aws login --profile aws-projects --region us-east-2
aws sts get-caller-identity --profile aws-projects
sam build --template-file aws/template.yaml
sam deploy --guided --region us-east-2 --profile aws-projects --stack-name traintrace-data --resolve-image-repos
aws cloudformation describe-stacks --stack-name traintrace-data --region us-east-2 --profile aws-projects --query 'Stacks[0].Outputs'
```

Upload after deployment, substituting RawBucketName from the outputs:

```powershell
aws s3 cp data-export/od-matrix.json s3://RAW_BUCKET/raw/od-matrix.json --region us-east-2 --profile aws-projects
```

In Athena select the returned workgroup and database. Wait for Lambda to write the Parquet object, then run queries.sql. Verify the row count matches the exporter before relying on the dataset. Query execution requires the caller's existing Athena, Glue and S3 access. No public API or anonymous access is created.

Deleting the stack retains the raw and processed buckets and all their data. Remove retained resources manually only when no longer needed. Re-export after network/fare model changes. This is a data pipeline, not an external station scraper; integrating an operator feed needs its documented source and schema.


## Verified deployment (30 November 2026)

- Profile: `aws-projects`; region: `us-east-2`
- Stack: `traintrace-data`
- Raw bucket: `traintrace-data-raw-753974168361`
- Processed bucket: `traintrace-data-databucket-uyjrpl2kvhtb`
- Glue database: `database-cqlvtq9aocis`; table: `od_matrix`
- Athena workgroup: `traintrace-data-queries`
- Live S3 event produced a 209,145-byte Parquet object. Athena count returned 29,756.
- This project cannot reserve Lambda concurrency; conditional S3 writes protect overlapping parser output instead.
- SAM CLI is available via `uvx --from aws-sam-cli sam` on this PC. Docker Desktop must be running for image builds.
