"""Phase 13 Role-Protected Analytics & Report Export API endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_current_auth_context, require_roles
from app.db.session import get_db
from app.models.auth import RoleName
from app.models.order import Order
from app.models.profile import VendorProfile
from app.services.analytics import (
    get_admin_finance_analytics,
    get_admin_languages_analytics,
    get_admin_orders_analytics,
    get_admin_overview_analytics,
    get_client_analytics,
    get_vendor_analytics,
)
from app.services.report_export import render_csv, render_pdf, render_xlsx

router = APIRouter(prefix="/analytics", tags=["Analytics & Reporting"])

AdminAuth = Annotated[AuthContext, Depends(require_roles(RoleName.ADMIN.value))]
ClientAuth = Annotated[AuthContext, Depends(require_roles(RoleName.CLIENT.value))]
VendorAuth = Annotated[AuthContext, Depends(require_roles(RoleName.VENDOR.value))]
AnyAuth = Annotated[AuthContext, Depends(get_current_auth_context)]
DbSession = Annotated[Session, Depends(get_db)]


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw or not raw.strip():
        return None
    try:
        dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Invalid date filter '{raw}'. Expected ISO-8601 date/datetime.",
        ) from exc


def _require_vendor_profile(db: Session, user_id) -> VendorProfile:
    vp = db.scalar(select(VendorProfile).where(VendorProfile.user_id == user_id))
    if vp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Vendor profile not found."
        )
    return vp


# ---------------------------------------------------------------------------
# Admin Analytics (ADMIN only)
# ---------------------------------------------------------------------------


@router.get("/admin/overview")
def analytics_admin_overview(
    _ctx: AdminAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    return get_admin_overview_analytics(
        db, start_date=_parse_iso(start_date), end_date=_parse_iso(end_date)
    )


@router.get("/admin/orders")
def analytics_admin_orders(
    _ctx: AdminAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    return get_admin_orders_analytics(
        db, start_date=_parse_iso(start_date), end_date=_parse_iso(end_date)
    )


@router.get("/admin/finance")
def analytics_admin_finance(
    _ctx: AdminAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    return get_admin_finance_analytics(
        db, start_date=_parse_iso(start_date), end_date=_parse_iso(end_date)
    )


@router.get("/admin/languages")
def analytics_admin_languages(
    _ctx: AdminAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    return get_admin_languages_analytics(
        db, start_date=_parse_iso(start_date), end_date=_parse_iso(end_date)
    )


@router.get("/admin/clients")
def analytics_admin_clients(
    _ctx: AdminAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    ov = get_admin_overview_analytics(
        db, start_date=_parse_iso(start_date), end_date=_parse_iso(end_date)
    )
    return {
        "total_clients": ov["total_clients"],
        "active_users": ov["active_users"],
        "monthly_registrations": ov["monthly_registrations"],
    }


@router.get("/admin/vendors")
def analytics_admin_vendors(
    _ctx: AdminAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    ov = get_admin_overview_analytics(
        db, start_date=_parse_iso(start_date), end_date=_parse_iso(end_date)
    )
    return {
        "total_vendors": ov["total_vendors"],
        "verified_vendors": ov["verified_vendors"],
        "unverified_vendors": ov["unverified_vendors"],
    }


# ---------------------------------------------------------------------------
# Client Analytics (CLIENT only, own data)
# ---------------------------------------------------------------------------


@router.get("/client/overview")
def analytics_client_overview(
    ctx: ClientAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    return get_client_analytics(
        db,
        client_user_id=ctx.user.id,
        start_date=_parse_iso(start_date),
        end_date=_parse_iso(end_date),
    )


@router.get("/client/orders")
def analytics_client_orders(
    ctx: ClientAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    data = get_client_analytics(
        db,
        client_user_id=ctx.user.id,
        start_date=_parse_iso(start_date),
        end_date=_parse_iso(end_date),
    )
    return {
        "orders": data["orders"],
        "by_category": data["by_category"],
        "by_language": data["by_language"],
    }


@router.get("/client/spending")
def analytics_client_spending(
    ctx: ClientAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    data = get_client_analytics(
        db,
        client_user_id=ctx.user.id,
        start_date=_parse_iso(start_date),
        end_date=_parse_iso(end_date),
    )
    return {
        "currency": data["currency"],
        "total_spending": data["total_spending"],
        "average_order_value": data["average_order_value"],
        "pending_payments": data["pending_payments"],
        "refunds_paid": data["refunds_paid"],
        "monthly_spending": data["monthly_spending"],
    }


# ---------------------------------------------------------------------------
# Vendor Analytics (VENDOR only, own data)
# ---------------------------------------------------------------------------


@router.get("/vendor/overview")
def analytics_vendor_overview(
    ctx: VendorAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    vp = _require_vendor_profile(db, ctx.user.id)
    return get_vendor_analytics(
        db,
        vendor_profile_id=vp.id,
        start_date=_parse_iso(start_date),
        end_date=_parse_iso(end_date),
    )


@router.get("/vendor/orders")
def analytics_vendor_orders(
    ctx: VendorAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    vp = _require_vendor_profile(db, ctx.user.id)
    data = get_vendor_analytics(
        db,
        vendor_profile_id=vp.id,
        start_date=_parse_iso(start_date),
        end_date=_parse_iso(end_date),
    )
    return {
        "orders": data["orders"],
        "by_category": data["by_category"],
        "by_language_completed": data["by_language_completed"],
    }


@router.get("/vendor/earnings")
def analytics_vendor_earnings(
    ctx: VendorAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    vp = _require_vendor_profile(db, ctx.user.id)
    data = get_vendor_analytics(
        db,
        vendor_profile_id=vp.id,
        start_date=_parse_iso(start_date),
        end_date=_parse_iso(end_date),
    )
    return {
        "currency": data["currency"],
        "gross_order_value": data["gross_order_value"],
        "platform_commission_deducted": data["platform_commission_deducted"],
        "net_earnings": data["net_earnings"],
        "payouts_completed": data["payouts_completed"],
        "monthly_earnings": data["monthly_earnings"],
    }


@router.get("/vendor/performance")
def analytics_vendor_performance(
    ctx: VendorAuth,
    db: DbSession,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict:
    vp = _require_vendor_profile(db, ctx.user.id)
    data = get_vendor_analytics(
        db,
        vendor_profile_id=vp.id,
        start_date=_parse_iso(start_date),
        end_date=_parse_iso(end_date),
    )
    return {
        "orders": data["orders"],
        "completion_rate_pct": data["completion_rate_pct"],
        "by_category": data["by_category"],
        "by_language_completed": data["by_language_completed"],
    }


# ---------------------------------------------------------------------------
# Role-Protected Report Export Center (CSV / XLSX / PDF)
# ---------------------------------------------------------------------------


@router.get("/reports/export")
def export_report(
    ctx: AnyAuth,
    db: DbSession,
    report_type: Literal["orders", "finance", "languages"] = Query(default="orders"),
    export_format: Literal["csv", "xlsx", "pdf"] = Query(default="csv", alias="format"),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> Response:
    s_dt = _parse_iso(start_date)
    e_dt = _parse_iso(end_date)
    is_admin = RoleName.ADMIN.value in ctx.roles
    is_vendor = RoleName.VENDOR.value in ctx.roles
    is_client = RoleName.CLIENT.value in ctx.roles

    headers: list[str]
    rows: list[list[str]]
    title: str
    safe_base: str

    if report_type == "orders":
        stmt = select(Order).order_by(Order.created_at.desc()).limit(5000)
        if is_admin:
            title = "Platform Orders Report"
            safe_base = "admin_orders_report"
        elif is_vendor:
            vp = _require_vendor_profile(db, ctx.user.id)
            stmt = stmt.where(Order.vendor_profile_id == vp.id)
            title = "Vendor Orders Report"
            safe_base = "vendor_orders_report"
        elif is_client:
            stmt = stmt.where(Order.client_user_id == ctx.user.id)
            title = "Client Orders Report"
            safe_base = "client_orders_report"
        else:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
        if s_dt is not None:
            stmt = stmt.where(Order.created_at >= s_dt)
        if e_dt is not None:
            stmt = stmt.where(Order.created_at <= e_dt)
        orders = list(db.scalars(stmt))
        headers = [
            "Order Number",
            "Status",
            "Language",
            "Amount (INR)",
            "Payment Status",
            "Created",
        ]
        rows = [
            [
                o.order_number,
                o.status,
                o.writing_language or "UNSPECIFIED",
                str(o.agreed_amount),
                o.payment_status,
                o.created_at.strftime("%Y-%m-%d") if o.created_at else "",
            ]
            for o in orders
        ]
    elif report_type == "finance":
        if is_admin:
            data = get_admin_finance_analytics(db, start_date=s_dt, end_date=e_dt)
            title = "Platform Finance Report (INR)"
            safe_base = "admin_finance_report"
            headers = ["Metric", "Value (INR)"]
            rows = [
                ["Gross Transaction Value", data["gross_transaction_value"]],
                ["Platform Commission Earned", data["platform_commission_earned"]],
                ["Vendor Gross Earnings", data["vendor_gross_earnings"]],
                ["Vendor Net Payable", data["vendor_net_payable"]],
                ["Payouts Completed", data["payouts_completed"]],
                ["Refunds Paid", data["refunds_paid"]],
            ]
        elif is_vendor:
            vp = _require_vendor_profile(db, ctx.user.id)
            data = get_vendor_analytics(db, vendor_profile_id=vp.id, start_date=s_dt, end_date=e_dt)
            title = "Vendor Earnings Report (INR)"
            safe_base = "vendor_earnings_report"
            headers = ["Metric", "Value (INR)"]
            rows = [
                ["Gross Order Value", data["gross_order_value"]],
                ["Platform Commission Deducted", data["platform_commission_deducted"]],
                ["Net Earnings", data["net_earnings"]],
                ["Payouts Completed", data["payouts_completed"]],
            ]
        else:
            data = get_client_analytics(
                db, client_user_id=ctx.user.id, start_date=s_dt, end_date=e_dt
            )
            title = "Client Spending Report (INR)"
            safe_base = "client_spending_report"
            headers = ["Metric", "Value (INR)"]
            rows = [
                ["Total Spending", data["total_spending"]],
                ["Average Order Value", data["average_order_value"]],
                ["Refunds Paid", data["refunds_paid"]],
            ]
    else:  # languages
        if is_admin:
            data = get_admin_languages_analytics(db, start_date=s_dt, end_date=e_dt)
            lang_rows = data["assignments_by_language"]
            safe_base = "admin_languages_report"
            title = "Platform Language Demand Report"
        elif is_vendor:
            vp = _require_vendor_profile(db, ctx.user.id)
            data = get_vendor_analytics(db, vendor_profile_id=vp.id, start_date=s_dt, end_date=e_dt)
            lang_rows = data["by_language_completed"]
            safe_base = "vendor_languages_report"
            title = "Vendor Completed Assignments by Language"
        else:
            data = get_client_analytics(
                db, client_user_id=ctx.user.id, start_date=s_dt, end_date=e_dt
            )
            lang_rows = data["by_language"]
            safe_base = "client_languages_report"
            title = "Client Assignments by Language"
        headers = ["Writing Language", "Count"]
        rows = [[item["language"], str(item["count"])] for item in lang_rows]

    if export_format == "csv":
        body = render_csv(headers, rows)
        media_type = "text/csv; charset=utf-8"
        ext = "csv"
    elif export_format == "xlsx":
        body = render_xlsx(headers, rows)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ext = "xlsx"
    else:
        body = render_pdf(title, headers, rows)
        media_type = "application/pdf"
        ext = "pdf"

    filename = f"{safe_base}.{ext}"
    return Response(
        content=body,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )
