"""Schemas for audit-system subscription change logging."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import HTTPException, Query
from pydantic import BaseModel, Field

from app.schemas.pagination import PaginationParams, build_paginated_data


class SubscriptionChangeAuditRequest(BaseModel):
    """Request body to record a subscription change audit event."""

    user_id: UUID = Field(
        description="UUID of the user whose subscription was changed",
        examples=["550e8400-e29b-41d4-a716-446655440000"],
    )
    change_details: str = Field(
        min_length=1,
        max_length=5000,
        description="Human-readable description of what changed",
        examples=["Changed plan from Basic to Premium"],
    )


class SubscriptionChangeAuditData(BaseModel):
    """Response payload after persisting an audit log entry."""

    log_id: UUID = Field(description="UUID of the created audit log entry")
    user_id: UUID = Field(description="User affected by the subscription change")
    change_details: str = Field(description="Recorded change description")
    description: str | None = Field(
        default=None,
        description="UI-safe confirmation message",
        examples=["Subscription change logged for compliance"],
    )
    status: str = Field(default="recorded", description="Audit entry status", examples=["recorded"])
    message: str | None = Field(
        default=None,
        description="Additional context for operators",
    )
    link: str | None = Field(
        default=None,
        description="Optional link to audit tooling in the admin UI",
        examples=["/audit-system/subscription-changes"],
    )
    created_at: datetime | None = Field(
        default=None,
        description="Timestamp when the audit event was recorded (UTC)",
    )


class AuditLogItemResponse(BaseModel):
    """Single audit log row for Super Admin review."""

    log_id: UUID = Field(
        description="Audit log entry identifier",
        examples=["550e8400-e29b-41d4-a716-446655440000"],
    )
    action: str = Field(
        description="Action or change performed (recorded details)",
        examples=["Changed plan from Basic to Premium"],
    )
    user_id: UUID = Field(
        description="User associated with the audited action",
        examples=["650e8400-e29b-41d4-a716-446655440001"],
    )
    timestamp: datetime = Field(
        description="When the action occurred (UTC)",
        examples=["2026-12-14T10:15:30Z"],
    )


class AuditLogListData(BaseModel):
    """Paginated audit logs for Super Admin audit log management."""

    audit_logs: list[AuditLogItemResponse] = Field(
        description="Audit log entries (same page as items)",
    )
    items: list[AuditLogItemResponse] = Field(description="Page of audit log entries")
    total: int = Field(description="Total matching rows", examples=[120])
    page: int = Field(description="Current page", examples=[1])
    limit: int = Field(description="Page size", examples=[20])
    total_pages: int = Field(description="Total pages", examples=[6])
    has_next: bool = Field(description="Whether a next page exists")
    has_previous: bool = Field(description="Whether a previous page exists")


def audit_log_pagination_query(
    page: Annotated[int, Query(ge=1, description="Page number (1-based)")] = 1,
    limit: Annotated[int, Query(ge=1, le=100, description="Items per page (max 100)")] = 20,
    sort: Annotated[
        str | None,
        Query(description="Sort field: created_at, user_id, log_id"),
    ] = "created_at",
    search: Annotated[
        str | None,
        Query(
            description=(
                "Search action text, actor id, or user id substring "
                "(case-insensitive)"
            ),
        ),
    ] = None,
) -> PaginationParams:
    """FastAPI dependency for super-admin audit log list pagination."""
    allowed = {"created_at", "user_id", "log_id"}
    if sort is not None and sort not in allowed:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Invalid sort field",
                "code": "VALIDATION_ERROR",
                "errors": [
                    {
                        "field": "sort",
                        "message": f"Must be one of: {', '.join(sorted(allowed))}",
                    },
                ],
            },
        )
    return PaginationParams(page=page, limit=limit, sort=sort, search=search)


def build_audit_log_list_data(
    items: list[AuditLogItemResponse],
    total: int,
    page: int,
    limit: int,
) -> AuditLogListData:
    """Build paginated audit log list including ticket ``audit_logs`` array."""
    paginated = build_paginated_data(items, total, page, limit)
    return AuditLogListData(
        audit_logs=paginated.items,
        items=paginated.items,
        total=paginated.total,
        page=paginated.page,
        limit=paginated.limit,
        total_pages=paginated.total_pages,
        has_next=paginated.has_next,
        has_previous=paginated.has_previous,
    )