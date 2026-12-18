from unittest.mock import patch

import pytest
from django.contrib.auth.models import User
from django.http import Http404
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APIClient

from api.exceptions import api_exception_handler


@override_settings(DEBUG=False)
def test_not_found_returns_structured_error_payload():
    client = APIClient()
    response = client.get("/api/does-not-exist/")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    body = response.json()
    assert "detail" in body
    assert "code" in body
    assert body["code"] == "not_found"

@pytest.mark.django_db
def test_simplejwt_dict_detail_uses_inner_detail_and_code():
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
    response = client.get("/api/auth/status/")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.json() == {
        "detail": "Given token not valid for any token type",
        "code": "token_not_valid",
    }


@pytest.mark.django_db
def test_field_validation_errors_are_flattened_as_field_message():
    user = User.objects.create_user(username="fielduser", password="pw-123456")
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.post(
        "/api/me/password/",
        {"current_password": "wrong", "new_password": "a", "confirm_password": "a"},
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json() == {
        "detail": "current_password: Incorrect password.",
        "code": "invalid",
    }


@pytest.mark.django_db
def test_nested_detail_key_is_not_prefixed():
    user = User.objects.create_user(username="listbody", password="pw-123456")
    client = APIClient()
    client.force_authenticate(user=user)
    response = client.patch("/api/me/profile/", [1, 2], format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json() == {"detail": "Invalid JSON object.", "code": "invalid"}


def test_http404_from_api_view_has_code():
    response = api_exception_handler(Http404("No such thing"), {})

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.data == {"detail": "Not found.", "code": "not_found"}


def test_unhandled_exception_is_logged_and_returns_generic_500():
    error = RuntimeError("boom")
    with patch("api.exceptions.logger") as mocked_logger:
        response = api_exception_handler(error, {"view": object()})

    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert response.data == {"detail": "An unexpected error occurred.", "code": "server_error"}
    mocked_logger.exception.assert_called_once()


@pytest.mark.django_db
def test_unhandled_exception_in_view_returns_500_payload():
    user = User.objects.create_user(username="boomuser", password="pw-123456")
    client = APIClient()
    client.force_authenticate(user=user)
    with (
        patch("api.views.auth_status.AuthStatusView.get", side_effect=RuntimeError("boom")),
        patch("api.exceptions.logger") as mocked_logger,
    ):
        response = client.get("/api/auth/status/")

    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert response.json()["code"] == "server_error"
    mocked_logger.exception.assert_called_once()
