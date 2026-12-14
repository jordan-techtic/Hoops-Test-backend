# Stripe integration configuration

Stripe credentials are managed secrets loaded at startup (`STRIPE_API_KEY`,
`STRIPE_WEBHOOK_SECRET`) via the secrets infrastructure described in
`docs/secrets_management.md`. Runtime code accesses keys only through
`Settings` or `StripeConfigurationService`.

## Environment

| Variable | Purpose |
|----------|---------|
| `STRIPE_API_KEY` | Secret API key for Stripe SDK calls |
| `STRIPE_WEBHOOK_SECRET` | Signing secret for webhook verification |

In production, store both values in Vault/AWS and hydrate with `SECRETS_BACKEND`.

## Webhooks

Configure your Stripe dashboard webhook endpoint to point at the public URL
exposed by future payment routes. For infrastructure verification, use:

```bash
python scripts/verify_stripe.py
```

This script authenticates against Stripe and simulates a signed webhook event using
`STRIPE_WEBHOOK_SECRET`.

## Rollback

Revert secrets in your secrets manager and set `SECRETS_BACKEND=env` with prior
keys in environment variables until rollback completes.