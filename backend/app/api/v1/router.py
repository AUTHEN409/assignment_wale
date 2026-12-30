"""Aggregate router for API v1."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin_pricing,
    admin_verifications,
    auth,
    client_profile,
    health,
    media,
    portals,
    pricing,
    quotations,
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
api_v1_router.include_router(writers.router)
api_v1_router.include_router(pricing.router)
api_v1_router.include_router(quotations.router)
api_v1_router.include_router(admin_pricing.router)
