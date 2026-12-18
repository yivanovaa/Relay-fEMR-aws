"""
Unit tests for the kit Lambdas. Run from the repo root:

    python -m pytest lambda/public-api-tests
"""
import json
import os
import sys
import unittest
import uuid
from unittest import mock

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "public-api"))
os.environ.setdefault("BUCKET_NAME", "test-bucket")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-west-2")

import kits_handler  # noqa: E402

with mock.patch("boto3.client"):
    import upload_dump  # noqa: E402

KIT_ID = str(uuid.uuid4())
CENTRAL = "http://skelechaingang-env.eba-i65amzvv.us-west-2.elasticbeanstalk.com"


def fake_response(status_code, data=None):
    """A stand-in for a requests.Response from Central."""
    response = mock.Mock()
    response.status_code = status_code
    response.json.return_value = data if data is not None else {}
    response.text = json.dumps(data or {})
    return response


def body(result):
    return json.loads(result["body"])


class KitsHandlerTests(unittest.TestCase):
    def post(self, payload):
        return kits_handler.lambda_handler(
            {"httpMethod": "POST", "body": json.dumps(payload)}, None
        )

    @mock.patch("kits_handler.requests.post")
    def test_register_forwards_only_allowed_fields(self, post):
        post.return_value = fake_response(201, {"kit_id": KIT_ID})
        result = self.post({"kit_id": KIT_ID.upper(), "name": "Kit A", "registered_at": "x"})
        self.assertEqual(result["statusCode"], 201)
        post.assert_called_once_with(
            f"{CENTRAL}/kits/", json={"kit_id": KIT_ID, "name": "Kit A"}, timeout=10
        )

    @mock.patch("kits_handler.requests.post")
    def test_register_rejects_bad_uuid_without_calling_central(self, post):
        for bad in ("nope", None, "../etc/passwd"):
            result = self.post({"kit_id": bad})
            self.assertEqual(result["statusCode"], 400)
        post.assert_not_called()

    def test_register_rejects_bad_json(self):
        result = kits_handler.lambda_handler({"httpMethod": "POST", "body": "{"}, None)
        self.assertEqual(result["statusCode"], 400)

    @mock.patch("kits_handler.requests.get")
    def test_get_kit(self, get):
        get.return_value = fake_response(404, {"message": "Kit not registered"})
        result = kits_handler.lambda_handler(
            {"httpMethod": "GET", "pathParameters": {"kitId": KIT_ID}}, None
        )
        self.assertEqual(result["statusCode"], 404)
        get.assert_called_once_with(f"{CENTRAL}/kits/{KIT_ID}/", timeout=10)

    @mock.patch("kits_handler.requests.post", side_effect=requests.exceptions.ConnectionError("down"))
    def test_central_down_returns_503(self, post):
        self.assertEqual(self.post({"kit_id": KIT_ID})["statusCode"], 503)


class UploadDumpTests(unittest.TestCase):
    def event(self, kit_id=KIT_ID, data="dump-bytes"):
        return {
            "pathParameters": {"id": kit_id},
            "body": data,
            "isBase64Encoded": False,
            "headers": {"Content-Type": "application/octet-stream"},
        }

    def setUp(self):
        patcher = mock.patch.object(upload_dump, "s3")
        self.s3 = patcher.start()
        self.addCleanup(patcher.stop)

    @mock.patch("upload_dump.requests.post", return_value=fake_response(200, {"allowed": True}))
    def test_registered_kit_uploads(self, post):
        result = upload_dump.lambda_handler(self.event(), None)
        self.assertEqual(result["statusCode"], 200)
        self.assertTrue(body(result)["s3_key"].startswith(f"{KIT_ID}/"))
        post.assert_called_once_with(f"{CENTRAL}/kits/{KIT_ID}/upload/", timeout=10)
        self.s3.put_object.assert_called_once()

    @mock.patch("upload_dump.requests.post", return_value=fake_response(404, {"allowed": False}))
    def test_unregistered_kit_rejected(self, post):
        result = upload_dump.lambda_handler(self.event(), None)
        self.assertEqual(result["statusCode"], 403)
        self.s3.put_object.assert_not_called()

    @mock.patch(
        "upload_dump.requests.post",
        return_value=fake_response(403, {"allowed": False, "message": "No valid license"}),
    )
    def test_central_refusal_passed_through(self, post):
        # Central can refuse a registered kit with 403 (e.g. future license checks).
        result = upload_dump.lambda_handler(self.event(), None)
        self.assertEqual(result["statusCode"], 403)
        self.assertEqual(body(result), "No valid license")
        self.s3.put_object.assert_not_called()

    @mock.patch("upload_dump.requests.post")
    def test_invalid_kit_id_rejected_before_central(self, post):
        result = upload_dump.lambda_handler(self.event(kit_id="not-a-uuid"), None)
        self.assertEqual(result["statusCode"], 400)
        post.assert_not_called()
        self.s3.put_object.assert_not_called()

    @mock.patch("upload_dump.requests.post", side_effect=requests.exceptions.Timeout("slow"))
    def test_central_down_fails_closed(self, post):
        result = upload_dump.lambda_handler(self.event(), None)
        self.assertEqual(result["statusCode"], 503)
        self.s3.put_object.assert_not_called()


if __name__ == "__main__":
    unittest.main()
