import boto3
import base64
import json
import logging
import os
import uuid
from datetime import datetime

import requests

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client('s3')
BUCKET_NAME = os.environ['BUCKET_NAME']


def lambda_handler(event, context):
    raw_kit_id = (event.get('pathParameters') or {}).get('id')

    if not raw_kit_id:
        return response(400, "Missing ID in path")

    try:
        kit_id = str(uuid.UUID(raw_kit_id))
    except ValueError:
        return response(400, "Kit ID must be a valid UUID")

    body = event.get('body')
    is_base64 = event.get('isBase64Encoded', False)
    headers = event.get("headers")
    content_type = headers.get('Content-Type', 'application/octet-stream') if headers else 'application/octet-stream'

    if not body:
        return response(400, "No file data provided.")

    # Only registered kits may upload. Fails closed: if Central cannot confirm
    # the kit, nothing is stored.
    denied = check_kit_can_upload(kit_id)
    if denied is not None:
        return denied

    file_data = base64.b64decode(body) if is_base64 else body.encode('utf-8')
    file_key = f"{kit_id}/{datetime.now().isoformat()}.sql.gz"

    s3.put_object(
        Bucket=BUCKET_NAME,
        Key=file_key,
        Body=file_data,
        ContentType=content_type
    )

    return response(200, {
        "message": "Uploaded",
        "s3_key": file_key
    })


def check_kit_can_upload(kit_id):
    """Return None if the kit may upload, otherwise the error response to send."""
    try:
        central_response = requests.post(
            f"http://skelechaingang-env.eba-i65amzvv.us-west-2.elasticbeanstalk.com/kits/{kit_id}/upload/",
            timeout=10,
        )
    except requests.exceptions.RequestException as error:
        logger.error("Could not reach Central to check kit %s: %s", kit_id, error)
        return response(503, "fEMR Central is unavailable, upload not accepted")

    if central_response.status_code == 200:
        return None
    if central_response.status_code == 404:
        logger.warning("Rejected upload from unregistered kit %s", kit_id)
        return response(403, "Kit is not registered with fEMR Central")
    if central_response.status_code == 403:
        message = central_response.json().get("message", "Kit is not allowed to upload")
        logger.warning("Rejected upload from kit %s: %s", kit_id, message)
        return response(403, message)

    logger.error("Unexpected kit check response for %s (%s): %s",
                 kit_id, central_response.status_code, central_response.text)
    return response(502, "Unexpected response from fEMR Central")


def response(status_code, body):
    return {
        'statusCode': status_code,
        'body': json.dumps(body),
        'headers': {
            'Content-Type': 'application/json'
        }
    }
