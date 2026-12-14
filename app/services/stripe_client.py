"""Stripe API client encapsulating SDK calls."""

from __future__ import annotations

from typing import Any

import stripe
from loguru import logger

from app.core.config import settings


class StripeClientError(RuntimeError):
    """Raised when Stripe API operations fail."""


class StripeClient:
    """Shared Stripe SDK adapter for payments and subscriptions."""

    def __init__(self, api_key: str | None = None) -> None:
        """
        Initialize the Stripe client.

        Args:
            api_key: Override API key; defaults to hydrated application settings.
        """
        self._api_key = api_key or settings.stripe_api_key
        if not self._api_key:
            raise StripeClientError("STRIPE_API_KEY is not configured")
        stripe.api_key = self._api_key

    def verify_connection(self) -> dict[str, Any]:
        """
        Authenticate with Stripe by retrieving the account profile.

        Returns:
            Stripe Account object as a dictionary.

        Raises:
            StripeClientError: When authentication fails.
        """
        try:
            account = stripe.Account.retrieve()
            return dict(account)
        except stripe.error.StripeError as exc:
            raise StripeClientError("Stripe authentication failed") from exc

    def create_customer(self, data: dict[str, Any]) -> dict[str, Any]:
        """
        Create a Stripe customer.

        Args:
            data: Customer creation payload.

        Returns:
            Created customer object.
        """
        try:
            customer = stripe.Customer.create(**data)
            return dict(customer)
        except stripe.error.StripeError as exc:
            raise StripeClientError("Failed to create Stripe customer") from exc

    def create_subscription(self, customer_id: str, plan_id: str) -> dict[str, Any]:
        """
        Create a subscription for a customer and price/plan identifier.

        Args:
            customer_id: Stripe customer ID.
            plan_id: Price or plan identifier.

        Returns:
            Created subscription object.
        """
        try:
            subscription = stripe.Subscription.create(
                customer=customer_id,
                items=[{"price": plan_id}],
            )
            return dict(subscription)
        except stripe.error.StripeError as exc:
            raise StripeClientError("Failed to create Stripe subscription") from exc

    def cancel_subscription(self, subscription_id: str) -> dict[str, Any]:
        """
        Cancel an active subscription.

        Args:
            subscription_id: Stripe subscription ID.

        Returns:
            Cancelled subscription object.
        """
        try:
            subscription = stripe.Subscription.cancel(subscription_id)
            return dict(subscription)
        except stripe.error.StripeError as exc:
            raise StripeClientError("Failed to cancel Stripe subscription") from exc

    def calculate_and_apply_proration(
        self,
        subscription_id: str,
        new_plan_id: str,
    ) -> float:
        """
        Preview proration via upcoming invoice, apply plan change, return amount in major units.

        Args:
            subscription_id: Stripe subscription id.
            new_plan_id: Target Stripe price/plan id.

        Returns:
            Proration amount in account currency major units (e.g. dollars).

        Raises:
            StripeClientError: When Stripe operations fail.
        """
        try:
            subscription = stripe.Subscription.retrieve(subscription_id)
            items = subscription.get("items", {}).get("data", [])
            if not items:
                raise StripeClientError("Subscription has no line items")
            item_id = items[0]["id"]
            customer = subscription.get("customer")
            customer_id = customer if isinstance(customer, str) else customer.get("id")

            invoice = stripe.Invoice.create_preview(
                customer=customer_id,
                subscription=subscription_id,
                subscription_details={
                    "items": [{"id": item_id, "price": new_plan_id}],
                },
            )
            proration_cents = 0
            lines = invoice.get("lines", {}).get("data", [])
            for line in lines:
                if line.get("proration"):
                    proration_cents += int(line.get("amount", 0))
            if proration_cents == 0:
                proration_cents = int(invoice.get("total", 0))

            stripe.Subscription.modify(
                subscription_id,
                items=[{"id": item_id, "price": new_plan_id}],
                proration_behavior="create_prorations",
            )
            return round(proration_cents / 100.0, 2)
        except StripeClientError:
            raise
        except stripe.error.StripeError as exc:
            raise StripeClientError("Failed to calculate or apply Stripe proration") from exc

    def retrieve_event(self, event_id: str) -> dict[str, Any]:
        """
        Retrieve a Stripe event by id.

        Args:
            event_id: Stripe event identifier.

        Returns:
            Event object as a dictionary.

        Raises:
            StripeClientError: When the event cannot be loaded.
        """
        try:
            event = stripe.Event.retrieve(event_id)
            return dict(event)
        except stripe.error.StripeError as exc:
            raise StripeClientError("Failed to retrieve Stripe event") from exc

    def construct_webhook_event(
        self,
        payload: bytes,
        signature_header: str,
        webhook_secret: str | None = None,
    ) -> dict[str, Any]:
        """
        Validate and parse a Stripe webhook payload.

        Args:
            payload: Raw request body bytes.
            signature_header: Value of the ``Stripe-Signature`` header.
            webhook_secret: Signing secret; defaults to application settings.

        Returns:
            Parsed Stripe event dictionary.

        Raises:
            StripeClientError: If signature verification fails.
        """
        secret = webhook_secret or settings.stripe_webhook_secret
        if not secret:
            raise StripeClientError("STRIPE_WEBHOOK_SECRET is not configured")
        try:
            event = stripe.Webhook.construct_event(payload, signature_header, secret)
            return dict(event)
        except ValueError as exc:
            raise StripeClientError("Invalid Stripe webhook payload") from exc
        except stripe.error.SignatureVerificationError as exc:
            raise StripeClientError("Stripe webhook signature verification failed") from exc

    def handle_webhook(self, event: dict[str, Any]) -> None:
        """
        Dispatch a verified Stripe webhook event.

        Callers should verify the payload with ``construct_webhook_event`` before
        invoking this method.

        Args:
            event: Stripe event dictionary.

        Raises:
            StripeClientError: If the event payload is missing required fields.
        """
        if not event.get("id"):
            raise StripeClientError("Stripe webhook event is missing id")
        event_type = event.get("type")
        if not event_type:
            raise StripeClientError("Stripe webhook event is missing type")
        logger.info("Processing Stripe webhook event type={event_type}", event_type=event_type)
        if event_type.startswith("customer.subscription."):
            logger.info("Subscription lifecycle event received")
        elif event_type.startswith("invoice."):
            logger.info("Invoice event received")
        elif event_type.startswith("payment_intent."):
            logger.info("Payment intent event received")
        else:
            logger.debug("Unhandled Stripe webhook event type={event_type}", event_type=event_type)