"""The S3 data lake (build plan 3.1, design 6.2).

    s3://<data bucket>/
      raw/<source>/<object>/dt=YYYY-MM-DD/part-NNNNN.json.gz   as pulled; expires after 90 days
      curated/<table>.parquet                                   common model
      marts/<mart>.parquet, marts/<mart>.arrow                  what the app loads
      app/snapshot.json, app/metrics.json, app/companies.json   first paint and the catalogue

One deployment serves one client, so the bucket root is the org. Functions copy what they need
to /tmp, run DuckDB there, and copy results back: the data is small (tens of MB at most), and
this keeps DuckDB's S3 extension, which DuckDB downloads at run time, out of Lambda.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import boto3


class Lake:
    def __init__(self, bucket: str, client: Any | None = None):
        self.bucket = bucket
        self.s3 = client or boto3.client("s3")

    def put(self, key: str, body: bytes, content_type: str = "application/octet-stream") -> None:
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=body, ContentType=content_type)

    def get(self, key: str) -> bytes:
        return self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()

    def keys(self, prefix: str) -> list[str]:
        out: list[str] = []
        for page in self.s3.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=prefix
        ):
            out += [o["Key"] for o in page.get("Contents", [])]
        return sorted(out)

    def delete(self, keys: list[str]) -> None:
        for i in range(0, len(keys), 1000):
            batch = [{"Key": k} for k in keys[i : i + 1000]]
            if batch:
                self.s3.delete_objects(Bucket=self.bucket, Delete={"Objects": batch})

    def download(self, prefix: str, dest: Path) -> int:
        """Copy every object under `prefix` to `dest`, keeping the path below the prefix."""
        n = 0
        for key in self.keys(prefix):
            target = Path(dest) / key[len(prefix) :].lstrip("/")
            if not target.resolve().is_relative_to(Path(dest).resolve()):
                raise ValueError(f"object key escapes the work folder: {key}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.get(key))
            n += 1
        return n

    def upload(self, folder: Path, prefix: str, pattern: str = "*") -> list[str]:
        """Copy files matching `pattern` in `folder` to `prefix/<name>`."""
        keys = []
        for path in sorted(Path(folder).glob(pattern)):
            if path.is_file():
                key = f"{prefix.rstrip('/')}/{path.name}"
                self.put(
                    key,
                    path.read_bytes(),
                    CONTENT_TYPES.get(path.suffix, "application/octet-stream"),
                )
                keys.append(key)
        return keys


CONTENT_TYPES = {
    ".json": "application/json",
    ".parquet": "application/vnd.apache.parquet",
    ".arrow": "application/vnd.apache.arrow.stream",
    ".gz": "application/gzip",
}
