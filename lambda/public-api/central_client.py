"""
Small helper for calling the fEMR Central (Django) API from Lambdas.

Uses only the standard library so Lambdas that are deployed without a
bundling step (like upload_dump) can import it.
"""
import json
import os
import urllib.error
import urllib.request
import uuid

DEFAULT_CENTRAL_API_URL = "http://skelechaingang-env.eba-i65amzvv.us-west-2.elasticbeanstalk.com"
TIMEOUT_SECONDS = 10


class CentralUnavailable(Exception):
    """Central could not be reached or returned an unexpected error."""


def central_url(path):
    base = os.environ.get("CENTRAL_API_URL") or DEFAULT_CENTRAL_API_URL
    return base.rstrip("/") + "/" + path.lstrip("/")


def normalize_kit_id(value):
    """Return the canonical lowercase UUID string, or None if value is not a UUID."""
    if not value:
        return None
    try:
        return str(uuid.UUID(str(value)))
    except ValueError:
        return None


def call_central(method, path, payload=None):
    """
    Call Central and return (status_code, parsed_json_body).

    HTTP error statuses (4xx/5xx) are returned, not raised, so callers can
    decide what each one means. Network failures raise CentralUnavailable.
    """
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        central_url(path),
        data=data,
        method=method,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, _parse(response.read())
    except urllib.error.HTTPError as error:
        return error.code, _parse(error.read())
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise CentralUnavailable(str(error)) from error


def _parse(raw):
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except ValueError:
        return {"raw": raw.decode("utf-8", errors="replace")}
