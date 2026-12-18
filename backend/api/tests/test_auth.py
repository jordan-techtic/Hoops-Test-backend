import pytest
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APIClient


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user(username="apiuser", password="test-password-123")


@pytest.mark.django_db
def test_auth_status_requires_authentication(api_client):
    response = api_client.get("/api/auth/status/")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    body = response.json()
    assert body["code"] == "not_authenticated"
    assert "detail" in body


@pytest.mark.django_db
def test_auth_status_succeeds_with_valid_token(api_client, user):
    token_response = api_client.post(
        "/api/auth/token/",
        {"username": "apiuser", "password": "test-password-123"},
        format="json",
    )
    assert token_response.status_code == status.HTTP_200_OK
    access = token_response.json()["access"]

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    response = api_client.get("/api/auth/status/")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "authenticated": True,
        "user_id": user.pk,
        "username": "apiuser",
    }


@pytest.mark.django_db
def test_token_obtain_pair_rejects_invalid_credentials(api_client, user):
    response = api_client.post(
        "/api/auth/token/",
        {"username": "apiuser", "password": "wrong-password"},
        format="json",
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    body = response.json()
    assert "detail" in body
    assert body["code"] == "authentication_failed"