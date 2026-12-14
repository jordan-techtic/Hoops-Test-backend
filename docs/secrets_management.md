# Secrets management

Sensitive configuration (`DATABASE_URL`, `JWT_SECRET`, `STRIPE_API_KEY`,
`STRIPE_WEBHOOK_SECRET`, `SENDGRID_API_KEY`, `SUPABASE_API_KEY`, `LOGGING_API_KEY`)
is loaded through a
pluggable secrets store with identity-based access policies.

## Backends

| `SECRETS_BACKEND` | Description |
|---------------------|-------------|
| `env` | Read from environment variables (local dev and rollback) |
| `vault` | HashiCorp Vault KV v2 (`VAULT_ADDR`, `VAULT_TOKEN`, `VAULT_MOUNT_PATH`) |
| `aws` | AWS Secrets Manager (`AWS_SECRETS_REGION`, `AWS_SECRETS_ID_PREFIX`) |

## Access policies

Policies are defined in `app/core/secrets_policy.py`. The API process uses
`SECRETS_SERVICE_IDENTITY` (default `hoops-api`) at startup to hydrate Settings.

Denied identities such as `unauthorized` cannot read any managed secret.

## Startup hydration

When `SECRETS_HYDRATE_ON_STARTUP=true`, the application overlays managed secrets
onto runtime settings before serving traffic. Missing secrets keep existing env
values so local development remains simple.

## Verification

```bash
python scripts/verify_secrets.py
```

## Rotation

Rotate values in Vault/AWS and redeploy or restart the API. Keep a backup of the
previous secret version in your manager until traffic is healthy.

## Rollback

Set `SECRETS_BACKEND=env` and provide secrets via environment injection to bypass
remote stores without code changes.