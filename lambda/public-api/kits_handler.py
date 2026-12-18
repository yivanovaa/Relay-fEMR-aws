"""
Kit registration API.

POST /kits            body: {"kit_id": "<uuid>", "name": "...", "organization": <id>}
                      Registers a kit with Central. Registering again returns
                      the existing kit unchanged.
GET  /kits/{kitId}    Returns the kit's registration.

Editing a kit is done in Central's Django admin, not through this public API.
"""
import json
import logging
import uuid

import requests

logger = logging.getLogger()
logger.setLevel(logging.INFO)

ALLOWED_REGISTER_FIELDS = ("name", "organization")


def lambda_handler(event, context):
    method = event.get("httpMethod", "")
    try:
        if method == "POST":
            return register_kit(event)
        if method == "GET":
            return get_kit(event)
        return response(405, {"message": f"Method {method} not allowed"})
    except requests.exceptions.RequestException as error:
        logger.error("Central unavailable: %s", error)
        return response(503, {"message": "fEMR Central is unavailable, try again later"})


def register_kit(event):
    try:
        body = json.loads(event.get("body") or "{}")
    except ValueError:
        return response(400, {"message": "Body must be JSON"})
    if not isinstance(body, dict):
        return response(400, {"message": "Body must be a JSON object"})

    kit_id = parse_kit_id(body.get("kit_id"))
    if kit_id is None:
        return response(400, {"message": "kit_id must be a valid UUID"})

    payload = {"kit_id": kit_id}
    for field in ALLOWED_REGISTER_FIELDS:
        if body.get(field) not in (None, ""):
            payload[field] = body[field]

    logger.info("Registering kit %s", kit_id)
    central_response = requests.post(
        "http://skelechaingang-env.eba-i65amzvv.us-west-2.elasticbeanstalk.com/kits/",
        json=payload,
        timeout=10,
    )
    if central_response.status_code in (200, 201, 400):
        return response(central_response.status_code, central_response.json())
    logger.error("Unexpected response from Central (%s): %s",
                 central_response.status_code, central_response.text)
    return response(502, {"message": "Unexpected response from fEMR Central"})


def get_kit(event):
    kit_id = parse_kit_id((event.get("pathParameters") or {}).get("kitId"))
    if kit_id is None:
        return response(400, {"message": "kitId must be a valid UUID"})

    central_response = requests.get(
        f"http://skelechaingang-env.eba-i65amzvv.us-west-2.elasticbeanstalk.com/kits/{kit_id}/",
        timeout=10,
    )
    if central_response.status_code in (200, 404):
        return response(central_response.status_code, central_response.json())
    logger.error("Unexpected response from Central (%s): %s",
                 central_response.status_code, central_response.text)
    return response(502, {"message": "Unexpected response from fEMR Central"})


def parse_kit_id(value):
    """Return the kit ID as a lowercase UUID string, or None if it isn't a UUID."""
    try:
        return str(uuid.UUID(str(value)))
    except ValueError:
        return None


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST",
            "Access-Control-Allow-Headers": "Content-Type",
        },
        "body": json.dumps(body),
    }
