# SendGrid configuration rollback

Use this runbook when SendGrid integration causes production issues after a configuration change.

## When to roll back

- Invalid or rotated `SENDGRID_API_KEY` blocks transactional email.
- Wrong `SENDGRID_FROM_EMAIL` causes SendGrid rejections.
- Accidental exposure of credentials requires key rotation.

## Roll back SendGrid (environment variables)

1. In your secrets manager (or deployment env), restore the **previous** values for:
   - `SENDGRID_API_KEY`
   - `SENDGRID_FROM_EMAIL`
2. Remove temporary overrides from `.env` on developer machines; never commit secrets.
3. Redeploy or restart application workers so `get_settings()` reloads configuration.
4. Verify: run unit tests `tests/unit/test_email_service.py` and `tests/unit/test_sendgrid_rollback.py`.
5. Optional live check: send one test message through an approved ops script using the restored key (never log the key).

## Roll back Stripe (optional)

If `STRIPE_API_KEY` was changed in the same release:

1. Restore the previous `STRIPE_API_KEY` in secrets management.
2. Redeploy and run `tests/unit/test_stripe_client.py`.

## Post-rollback

- Rotate any compromised SendGrid or Stripe keys in the provider dashboards.
- Document the incident and confirm `.env.example` still lists placeholders only.

## Automated verification

CI runs `tests/unit/test_sendgrid_rollback.py`, which validates that missing configuration fails closed (no send, no secret in error payloads).