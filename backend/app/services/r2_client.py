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
    """List every object in the bucket (handles pagination).

    Returns an empty list if R2 is not configured instead of crashing.
    """
    if not is_configured():
        logger.info("R2 not configured — returning empty object list")
        return []
    s = get_settings()
    try:
        client = _client()
        results: List[R2Object] = []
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
        results.sort(key=lambda o: o.key)
        return results
    except R2Error:
        raise
    except (BotoCoreError, ClientError, Exception) as exc:
        logger.exception("R2 list_objects failed")
        raise R2Error(f"Could not list R2 objects: {exc}") from exc


def get_object_bytes(key: str) -> bytes:
    """Download a single object into memory."""
    if not is_configured():
        raise R2Error("Cloudflare R2 is not configured.")
    s = get_settings()
    try:
        client = _client()
        resp = client.get_object(Bucket=s.r2_bucket, Key=key)
        return resp["Body"].read()
    except R2Error:
        raise
    except (BotoCoreError, ClientError, Exception) as exc:
        logger.exception("R2 get_object failed for key=%s", key)
        raise R2Error(f"Could not download '{key}' from R2: {exc}") from exc


def head_object_size(key: str) -> Optional[int]:
    if not is_configured():
        return None
    s = get_settings()
    try:
        client = _client()
        resp = client.head_object(Bucket=s.r2_bucket, Key=key)
        return int(resp.get("ContentLength", 0))
    except (BotoCoreError, ClientError, Exception):
        return None
