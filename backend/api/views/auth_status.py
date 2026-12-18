from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class AuthStatusView(APIView):
    """Confirms the request carries a valid JWT. Used to verify the authentication stack."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        user = request.user
        return Response(
            {
                "authenticated": True,
                "user_id": user.pk,
                "username": user.get_username(),
            }
        )