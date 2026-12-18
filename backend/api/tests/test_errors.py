from django.test import override_settings
from rest_framework import status
from rest_framework.test import APIClient


@override_settings(DEBUG=False)
def test_not_found_returns_structured_error_payload():
    client = APIClient()
    response = client.get("/api/does-not-exist/")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    body = response.json()
    assert "detail" in body
    assert "code" in body
    assert body["code"] == "not_found"