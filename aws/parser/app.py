import io
import json
import os
import math
from urllib.parse import unquote_plus
import boto3
from botocore.exceptions import ClientError
import pyarrow as pa
import pyarrow.parquet as pq

SCHEMA = pa.schema([
    ("origin_id", pa.string()), ("origin_name", pa.string()), ("origin_line", pa.string()),
    ("destination_id", pa.string()), ("destination_name", pa.string()), ("destination_line", pa.string()),
    ("estimated_minutes", pa.float64()), ("estimated_fare_thb", pa.float64()),
    ("transfers", pa.int64()), ("stops", pa.int64()), ("path", pa.list_(pa.string())),
    ("is_estimate", pa.bool_()), ("generated_at", pa.string())])

def parse(payload):
    if payload.get("schema_version") != 1:
        raise ValueError("Unsupported schema version")
    if not isinstance(payload.get("generated_at"), str) or not payload["generated_at"]:
        raise ValueError("Missing generation timestamp")
    rows = payload["rows"]
    n = payload["station_count"]
    if type(n) is not int or n < 2 or len(rows) != n * (n - 1):
        raise ValueError("Incomplete directed OD matrix")
    seen = set()
    origins = set()
    for row in rows:
        for field in ("estimated_minutes", "estimated_fare_thb", "transfers", "stops"):
            value = row[field]
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError(f"Invalid numeric field: {field}")
        for field in ("transfers", "stops"):
            if type(row[field]) is not int:
                raise ValueError(f"Expected integer: {field}")
        pair = (row["origin_id"], row["destination_id"])
        if any(not isinstance(value, str) or not value for value in pair):
            raise ValueError("Invalid station identifier")
        if pair[0] == pair[1] or pair in seen:
            raise ValueError("Duplicate or self pair")
        seen.add(pair)
        origins.update(pair)
        if row["is_estimate"] is not True or row["estimated_minutes"] < 0 or row["estimated_fare_thb"] < 0:
            raise ValueError("Invalid estimates")
        if row["path"][0] != pair[0] or row["path"][-1] != pair[1]:
            raise ValueError("Invalid route endpoints")
    if len(origins) != n:
        raise ValueError("Station count mismatch")
    return pa.Table.from_pylist([dict(r, generated_at=payload["generated_at"]) for r in rows], schema=SCHEMA)

def handler(event, context):
    s3 = boto3.client("s3")
    count = 0
    for record in event["Records"]:
        source = record["s3"]
        key = unquote_plus(source["object"]["key"])
        if key != "raw/od-matrix.json":
            continue
        # Read current object: retries and out-of-order notifications converge on latest export.
        try:
            previous = s3.head_object(Bucket=os.environ["OUTPUT_BUCKET"], Key="processed/od_matrix/data.parquet")
            condition = {"IfMatch": previous["ETag"]}
        except ClientError as error:
            if error.response["Error"]["Code"] not in ("404", "NoSuchKey"):
                raise
            condition = {"IfNoneMatch": "*"}
        response = s3.get_object(Bucket=source["bucket"]["name"], Key=key)
        if response["ContentLength"] > 50_000_000:
            raise ValueError("Input exceeds 50 MB")
        body = response["Body"]
        try:
            raw = body.read(50_000_001)
        finally:
            body.close()
        if len(raw) > 50_000_000:
            raise ValueError("Input exceeds 50 MB")
        table = parse(json.loads(raw))
        output = io.BytesIO()
        pq.write_table(table, output, compression="snappy")
        s3.put_object(Bucket=os.environ["OUTPUT_BUCKET"], Key="processed/od_matrix/data.parquet", Body=output.getvalue(), ContentType="application/vnd.apache.parquet", **condition)
        count += table.num_rows
    return {"rows_written": count}

