# Centralized logging

The API forwards structured logs to a centralized aggregation HTTP intake configured
via `LOGGING_ENDPOINT`. Local stderr logging through loguru always remains enabled.

## Environment

| Variable | Purpose |
|----------|---------|
| `LOGGING_ENABLED` | Master switch for remote forwarding |
| `LOGGING_ENDPOINT` | HTTP POST intake for log batches |
| `LOGGING_QUERY_ENDPOINT` | Optional GET endpoint for verification queries |
| `LOGGING_API_KEY` | Bearer token (inject from secrets manager in production) |
| `LOGGING_SERVICE_NAME` | Service identifier on each record |
| `LOGGING_BATCH_SIZE` | Buffer size before automatic flush |
| `LOGGING_HTTP_TIMEOUT_SECONDS` | HTTP client timeout |

## Payload shape

```json
{
  "service": "hoops-api",
  "environment": "development",
  "logs": [
    {
      "timestamp": "2026-12-14T12:00:00+00:00",
      "level": "INFO",
      "message": "HTTP request completed",
      "source": "fastapi",
      "service": "hoops-api",
      "environment": "development",
      "metadata": {
        "request_id": "uuid",
        "path": "/api/v1/health"
      }
    }
  ]
}
```

## Mobile clients

Mobile apps should POST the same batch envelope directly to `LOGGING_ENDPOINT` with
`source` set to `mobile` on each record. Use `LOGGING_API_KEY` as the `Authorization`
header when required by your collector.

## Verification

```bash
python scripts/verify_centralized_logging.py
```

## Rollback

Unset `LOGGING_ENDPOINT` or set `LOGGING_ENABLED=false` to stop remote forwarding.
Local logging is unaffected.