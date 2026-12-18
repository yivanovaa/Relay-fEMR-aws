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

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "public-api"))
os.environ.setdefault("BUCKET_NAME", "test-bucket")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-west-2")

import central_client  # noqa: E402
import kits_handler  # noqa: E402

with mock.patch("boto3.client"):
    import upload_dump  # noqa: E402

KIT_ID = str(uuid.uuid4())


def body(result):
    return json.loads(result["body"])


class NormalizeKitIdTests(unittest.TestCase):
    def test_accepts_and_lowercases_uuid(self):
        self.assertEqual(central_client.normalize_kit_id(KIT_ID.upper()), KIT_ID)

    def test_rejects_non_uuid(self):
        self.assertIsNone(central_client.normalize_kit_id("abc"))
        self.assertIsNone(central_client.normalize_kit_id(None))
        self.assertIsNone(central_client.normalize_kit_id("../etc/passwd"))


class KitsHandlerTests(unittest.TestCase):
    def post(self, payload):
        return kits_handler.lambda_handler(
            {"httpMethod": "POST", "body": json.dumps(payload)}, None
        )

    @mock.patch("kits_handler.call_central")
    def test_register_forwards_only_allowed_fields(self, call):
        call.return_value = (201, {"kit_id": KIT_ID})
        result = self.post({"kit_id": KIT_ID, "name": "Kit A", "registered_at": "x"})
        self.assertEqual(result["statusCode"], 201)
        call.assert_called_once_with("POST", "kits/", {"kit_id": KIT_ID, "name": "Kit A"})

    @mock.patch("kits_handler.call_central")
    def test_register_rejects_bad_uuid_without_calling_central(self, call):
        result = self.post({"kit_id": "nope"})
        self.assertEqual(result["statusCode"], 400)
        call.assert_not_called()

    def test_register_rejects_bad_json(self):
        result = kits_handler.lambda_handler({"httpMethod": "POST", "body": "{"}, None)
        self.assertEqual(result["statusCode"], 400)

    @mock.patch("kits_handler.call_central")
    def test_get_kit(self, call):
        call.return_value = (404, {"message": "Kit not registered"})
        result = kits_handler.lambda_handler(
            {"httpMethod": "GET", "pathParameters": {"kitId": KIT_ID}}, None
        )
        self.assertEqual(result["statusCode"], 404)
        call.assert_called_once_with("GET", f"kits/{KIT_ID}/")

    @mock.patch("kits_handler.call_central", side_effect=central_client.CentralUnavailable("down"))
    def test_central_down_returns_503(self, call):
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

    @mock.patch("upload_dump.call_central", return_value=(200, {"allowed": True}))
    def test_registered_kit_uploads(self, call):
        result = upload_dump.lambda_handler(self.event(), None)
        self.assertEqual(result["statusCode"], 200)
        self.assertTrue(body(result)["s3_key"].startswith(f"{KIT_ID}/"))
        self.s3.put_object.assert_called_once()

    @mock.patch("upload_dump.call_central", return_value=(404, {"allowed": False}))
    def test_unregistered_kit_rejected(self, call):
        result = upload_dump.lambda_handler(self.event(), None)
        self.assertEqual(result["statusCode"], 403)
        self.s3.put_object.assert_not_called()

    @mock.patch("upload_dump.call_central", return_value=(403, {"allowed": False, "message": "No valid license"}))
    def test_central_refusal_passed_through(self, call):
        # Central can refuse a registered kit with 403 (e.g. future license checks).
        result = upload_dump.lambda_handler(self.event(), None)
        self.assertEqual(result["statusCode"], 403)
        self.assertEqual(body(result), "No valid license")
        self.s3.put_object.assert_not_called()

    @mock.patch("upload_dump.call_central")
    def test_invalid_kit_id_rejected_before_central(self, call):
        result = upload_dump.lambda_handler(self.event(kit_id="not-a-uuid"), None)
        self.assertEqual(result["statusCode"], 400)
        call.assert_not_called()
        self.s3.put_object.assert_not_called()

    @mock.patch("upload_dump.call_central", side_effect=central_client.CentralUnavailable("down"))
    def test_central_down_fails_closed(self, call):
        result = upload_dump.lambda_handler(self.event(), None)
        self.assertEqual(result["statusCode"], 503)
        self.s3.put_object.assert_not_called()


if __name__ == "__main__":
    unittest.main()
