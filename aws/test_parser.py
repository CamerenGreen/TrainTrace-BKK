import json
import io
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "parser"))
from app import parse
import pyarrow.parquet as pq
payload = json.loads(Path("data-export/od-matrix.json").read_text())
table = parse(payload)
stream = io.BytesIO()
pq.write_table(table, stream, compression="snappy")
restored = pq.read_table(io.BytesIO(stream.getvalue()))
assert restored.equals(table)
rows = table.to_pylist()
assert any(r["origin_id"] == "bts-sukhumvit:E4" and r["destination_id"] == "bts-sukhumvit:E9" and r["estimated_fare_thb"] == 35 for r in rows)
for bad in [dict(payload, schema_version=2), dict(payload, rows=payload["rows"][:-1]), dict(payload, rows=[payload["rows"][0]] * len(rows))]:
    try:
        parse(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid payload accepted")
print(f"Passed: {table.num_rows} rows, Parquet round trip, sample fare, invalid version, incomplete matrix and duplicate rejection")

# Exercise the actual S3 event handler without AWS credentials.
import os
import app
class FakeS3:
    def __init__(self):
        self.writes = []
    def head_object(self, **kwargs):
        return {"ETag": '"previous"'} 
    def get_object(self, **kwargs):
        assert kwargs == {"Bucket": "raw-test", "Key": "raw/od-matrix.json"}
        body = json.dumps(payload).encode()
        return {"ContentLength": len(body), "Body": io.BytesIO(body)}
    def put_object(self, **kwargs):
        self.writes.append(kwargs)
fake = FakeS3()
app.boto3.client = lambda name: fake
os.environ["OUTPUT_BUCKET"] = "processed-test"
event = {"Records": [{"s3": {"bucket": {"name": "raw-test"}, "object": {"key": "raw%2Fod-matrix.json"}}}]}
for _ in range(2):
    assert app.handler(event, None)["rows_written"] == len(rows)
assert fake.writes[0]["Key"] == fake.writes[1]["Key"] == "processed/od_matrix/data.parquet"
assert pq.read_table(io.BytesIO(fake.writes[0]["Body"])).num_rows == len(rows)
assert fake.writes[0]["Bucket"] == "processed-test"
print("Passed: S3 event decoding, output bucket, Parquet upload and duplicate-event overwrite")

assert all(w["IfMatch"] == '"previous"' for w in fake.writes)
from botocore.exceptions import ClientError
class EmptyS3(FakeS3):
    def head_object(self, **kwargs):
        raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
empty = EmptyS3()
app.boto3.client = lambda name: empty
app.handler(event, None)
assert empty.writes[0]["IfNoneMatch"] == "*"
print("Passed: existing-output and first-upload conditional writes")

for field, value in [("estimated_minutes", float("nan")), ("estimated_fare_thb", float("inf")), ("transfers", 1.5), ("stops", True)]:
    invalid = dict(payload, rows=[dict(payload["rows"][0], **{field: value}), *payload["rows"][1:]])
    try:
        parse(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError(f"Accepted invalid {field}")
print("Passed: nonfinite, boolean and fractional metric rejection")
