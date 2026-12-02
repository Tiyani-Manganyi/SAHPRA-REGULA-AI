"""Cloudflare R2 access via the S3-compatible API (boto3).

R2 credentials live only here, on the server. The browser never receives them.
"""
from __future__ import annotations

import logging
from functools import lru_cache
from typing import List, Optional

import boto3
from botocore.client import Config
from botocore.exceptions import BotoCoreError, ClientError

from ..config import get_settings
from ..schemas import R2Object

logger = logging.getLogger(__name__)


class R2Error(RuntimeError):
    """Raised when an R2 operation fails or R2 is not configured."""


@lru_cache
def _client():
    s = get_settings()
    if not (s.r2_endpoint and s.r2_access_key_id and s.r2_secret_access_key and s.r2_bucket):
        raise R2Error("Cloudflare R2 is not configured. Set R2_ENDPOINT, "
                      "R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY and R2_BUCKET.")
    return boto3.client(
        "s3",
        endpoint_url=s.r2_endpoint,
        aws_access_key_id=s.r2_access_key_id,
        aws_secret_access_key=s.r2_secret_access_key,
        region_name=s.r2_region,
        config=Config(signature_version="s3v4", retries={"max_attempts": 3, "mode": "standard"}),
    )


def is_configured() -> bool:
    s = get_settings()
    return bool(s.r2_endpoint and s.r2_access_key_id and s.r2_secret_access_key and s.r2_bucket)


def list_objects(prefix: str = "") -> List[R2Object]:
    """List every object in the bucket (handles pagination)."""
    s = get_settings()
    client = _client()
    results: List[R2Object] = []
    try:
        paginator = client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=s.r2_bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                lm = obj.get("LastModified")
                results.append(
                    R2Object(
                        key=obj["Key"],
                        size=int(obj.get("Size", 0)),
                        last_modified=lm.isoformat() if lm else None,
                        e_tag=(obj.get("ETag") or "").strip('"') or None,
                    )
                )
    except (BotoCoreError, ClientError) as exc:
        logger.exception("R2 list_objects failed")
        raise R2Error(f"Could not list R2 objects: {exc}") from exc
    results.sort(key=lambda o: o.key)
    return results


def get_object_bytes(key: str) -> bytes:
    """Download a single object into memory."""
    s = get_settings()
    client = _client()
    try:
        resp = client.get_object(Bucket=s.r2_bucket, Key=key)
        return resp["Body"].read()
    except (BotoCoreError, ClientError) as exc:
        logger.exception("R2 get_object failed for key=%s", key)
        raise R2Error(f"Could not download '{key}' from R2: {exc}") from exc


def head_object_size(key: str) -> Optional[int]:
    s = get_settings()
    client = _client()
    try:
        resp = client.head_object(Bucket=s.r2_bucket, Key=key)
        return int(resp.get("ContentLength", 0))
    except (BotoCoreError, ClientError):
        return None
