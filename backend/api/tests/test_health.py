from unittest.mock import patch

import pytest
from django.db.utils import OperationalError
from rest_framework import status
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_returns_healthy_when_database_is_available():
    client = APIClient()
    response = client.get("/api/health/")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "healthy", "database": "ok"}


def test_health_returns_degraded_when_database_is_unavailable():
    client = APIClient()
    with patch(
        "api.views.health.connection.ensure_connection",
        side_effect=OperationalError("connection failed"),
    ):
        response = client.get("/api/health/")

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.json() == {"status": "degraded", "database": "unavailable"}


@pytest.mark.django_db
def test_health_does_not_require_authentication():
    client = APIClient()
    response = client.get("/api/health/")

    assert response.status_code == status.HTTP_200_OK