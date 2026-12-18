import logging

from django.db import connection
from django.db.utils import OperationalError
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class HealthView(APIView):
    """Liveness and database connectivity check for load balancers and monitoring."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request: Request) -> Response:
        database_status = "ok"
        http_status = 200

        try:
            connection.ensure_connection()
        except OperationalError:
            logger.exception("Health check database connection failed")
            database_status = "unavailable"
            http_status = 503

        payload = {
            "status": "healthy" if database_status == "ok" else "degraded",
            "database": database_status,
        }
        return Response(payload, status=http_status)