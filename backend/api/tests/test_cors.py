import pytest
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APIClient


@pytest.mark.django_db
@override_settings(
    FRONTEND_ORIGIN="http://localhost:5173",
    CORS_ALLOWED_ORIGINS=["http://localhost:5173"],
)
def test_cors_allows_configured_frontend_origin():
    client = APIClient()
    response = client.get(
        "/api/health/",
        HTTP_ORIGIN="http://localhost:5173",
    )

    assert response.status_code == status.HTTP_200_OK
    assert response["Access-Control-Allow-Origin"] == "http://localhost:5173"