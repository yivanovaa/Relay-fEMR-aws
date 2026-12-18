import uuid

from django.test import TestCase
from rest_framework.test import APIClient

from .models import Kit, Organization


class KitApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.kit_id = str(uuid.uuid4())

    def register(self, **extra):
        return self.client.post("/kits/", {"kit_id": self.kit_id, **extra}, format="json")

    def test_register_new_kit_is_pending(self):
        response = self.register(name="Kit A")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], Kit.STATUS_PENDING)
        self.assertEqual(response.data["kit_id"], self.kit_id)

    def test_register_ignores_client_supplied_status(self):
        response = self.register(status=Kit.STATUS_ACTIVE)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], Kit.STATUS_PENDING)

    def test_register_is_idempotent_and_keeps_status(self):
        self.register()
        Kit.objects.filter(kit_id=self.kit_id).update(status=Kit.STATUS_ACTIVE)
        response = self.register()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], Kit.STATUS_ACTIVE)
        self.assertEqual(Kit.objects.count(), 1)

    def test_register_rejects_invalid_uuid(self):
        response = self.client.post("/kits/", {"kit_id": "not-a-uuid"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_register_with_organization(self):
        org = Organization.objects.create()
        response = self.register(organization=org.id)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Kit.objects.get(kit_id=self.kit_id).organization_id, org.id)

    def test_get_unknown_kit_returns_404(self):
        response = self.client.get(f"/kits/{uuid.uuid4()}/")
        self.assertEqual(response.status_code, 404)

    def test_patch_status(self):
        self.register()
        response = self.client.patch(
            f"/kits/{self.kit_id}/", {"status": Kit.STATUS_REVOKED}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Kit.objects.get(kit_id=self.kit_id).status, Kit.STATUS_REVOKED)

    def test_patch_cannot_change_kit_id(self):
        self.register()
        response = self.client.patch(
            f"/kits/{self.kit_id}/", {"kit_id": str(uuid.uuid4())}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_upload_check_unknown_kit(self):
        response = self.client.post(f"/kits/{uuid.uuid4()}/upload/")
        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.data["allowed"])

    def test_upload_check_pending_kit_allowed_and_recorded(self):
        self.register()
        response = self.client.post(f"/kits/{self.kit_id}/upload/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["allowed"])
        self.assertIsNotNone(Kit.objects.get(kit_id=self.kit_id).last_upload_at)

    def test_upload_check_revoked_kit_forbidden(self):
        self.register()
        Kit.objects.filter(kit_id=self.kit_id).update(status=Kit.STATUS_REVOKED)
        response = self.client.post(f"/kits/{self.kit_id}/upload/")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(response.data["allowed"])
