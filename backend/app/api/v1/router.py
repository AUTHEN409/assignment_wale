"""Aggregate router for API v1."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    accounting,
    admin_ops,
    admin_orders,
    admin_pricing,
    admin_verifications,
    analytics,
    auth,
    chat,
    client_profile,
    health,
    locations,
    manual_payments,
    media,
    notifications,
    orders,
    portals,
    pricing,
    quotations,
    reviews,
    vendor_profile,
    writers,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(portals.router)
api_v1_router.include_router(media.router)
api_v1_router.include_router(client_profile.router)
api_v1_router.include_router(vendor_profile.router)
api_v1_router.include_router(admin_verifications.router)
# Register locations BEFORE writers so /writers/nearby matches before /writers/{vendor_id}.
api_v1_router.include_router(locations.router)
api_v1_router.include_router(writers.router)
api_v1_router.include_router(pricing.router)
api_v1_router.include_router(quotations.router)
api_v1_router.include_router(admin_pricing.router)
api_v1_router.include_router(orders.router)
api_v1_router.include_router(admin_orders.router)
api_v1_router.include_router(chat.router)
api_v1_router.include_router(manual_payments.router)
api_v1_router.include_router(accounting.router)
api_v1_router.include_router(notifications.router)
api_v1_router.include_router(admin_ops.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(reviews.router)
