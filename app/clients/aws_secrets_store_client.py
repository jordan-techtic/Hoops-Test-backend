"""AWS Secrets Manager adapter."""

from loguru import logger

from app.core.config import settings


class AwsSecretsStoreClient:
    """Fetches secrets from AWS Secrets Manager by secret id prefix."""

    def __init__(
        self,
        region_name: str | None = None,
        secret_id_prefix: str | None = None,
    ) -> None:
        """
        Initialize AWS client configuration.

        Args:
            region_name: AWS region for Secrets Manager.
            secret_id_prefix: Prefix for secret ARNs/names (e.g. hoops/prod/).
        """
        self._region = region_name or settings.aws_secrets_region
        self._prefix = secret_id_prefix or settings.aws_secrets_id_prefix or "hoops/"

    def get_secret_value(self, secret_name: str) -> str | None:
        """
        Read a secret from AWS Secrets Manager.

        Args:
            secret_name: Logical secret identifier.

        Returns:
            Secret string or None when missing/unavailable.
        """
        if not self._region:
            logger.warning("AWS secrets region is not configured")
            return None
        secret_id = f"{self._prefix}{secret_name}"
        try:
            import boto3
            from botocore.exceptions import BotoCoreError, ClientError
        except ImportError:
            logger.error("boto3 is required for SECRETS_BACKEND=aws")
            return None

        try:
            client = boto3.client("secretsmanager", region_name=self._region)
            response = client.get_secret_value(SecretId=secret_id)
            if "SecretString" in response:
                return response["SecretString"]
            return None
        except (ClientError, BotoCoreError) as exc:
            logger.warning(
                "AWS secret read failed for {name}: {error}",
                name=secret_name,
                error=str(exc),
            )
            return None