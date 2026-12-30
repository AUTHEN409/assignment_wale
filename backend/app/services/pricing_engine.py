"""Centralized server-side Decimal pricing calculation engine.

All financial arithmetic uses Decimal with ROUND_HALF_UP to 0.01 — never float.
Never trust prices calculated by the frontend.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from fastapi import HTTPException, status

from app.models.pricing import (
    ComplexityLevel,
    PlatformPricingPolicy,
    PricingModel,
    VendorServicePricing,
)

MONEY_QUANT = Decimal("0.01")
HUNDRED = Decimal("100")


def to_money(value: Decimal | int | str) -> Decimal:
    """Round any exact numeric value to 2 decimal places using ROUND_HALF_UP."""
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid monetary value.",
        ) from exc
    return dec.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def determine_urgency_bucket(deadline_at: datetime, *, now: datetime | None = None) -> str:
    """Map time-to-deadline into a deterministic urgency surcharge bucket."""
    current = now or datetime.now(UTC)
    hours_left = (ensure_utc(deadline_at) - current).total_seconds() / 3600.0
    if hours_left <= 24:
        return "UNDER_24H"
    if hours_left <= 48:
        return "UNDER_48H"
    if hours_left <= 72:
        return "UNDER_72H"
    return "STANDARD"


def _parse_pct(raw: Any, *, field_name: str, max_pct: Decimal) -> Decimal:
    if raw is None or raw == "":
        return Decimal("0.00")
    try:
        pct = to_money(raw)
    except HTTPException:
        pct = Decimal("0.00")
    if pct < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{field_name} cannot be negative.",
        )
    if pct > max_pct:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{field_name} ({pct}%) exceeds platform limit ({max_pct}%).",
        )
    return pct


@dataclass(frozen=True)
class PriceBreakdown:
    estimate_available: bool
    pricing_model: str
    currency: str
    urgency_bucket: str
    base_amount: Decimal
    quantity_amount: Decimal
    complexity_charge: Decimal
    urgency_charge: Decimal
    additional_charge: Decimal
    discount_amount: Decimal
    subtotal_amount: Decimal
    platform_commission_rate_pct: Decimal
    platform_commission_amount: Decimal
    writer_expected_earnings: Decimal
    client_total_payable: Decimal

    def to_snapshot(
        self, *, policy_scope: str, extras: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Serialize exact stringified Decimal amounts for immutable quotation snapshots."""
        data: dict[str, Any] = {
            "policy_scope": policy_scope,
            "estimate_available": self.estimate_available,
            "pricing_model": self.pricing_model,
            "currency": self.currency,
            "urgency_bucket": self.urgency_bucket,
            "base_amount": str(self.base_amount),
            "quantity_amount": str(self.quantity_amount),
            "complexity_charge": str(self.complexity_charge),
            "urgency_charge": str(self.urgency_charge),
            "additional_charge": str(self.additional_charge),
            "discount_amount": str(self.discount_amount),
            "subtotal_amount": str(self.subtotal_amount),
            "platform_commission_rate_pct": str(self.platform_commission_rate_pct),
            "platform_commission_amount": str(self.platform_commission_amount),
            "writer_expected_earnings": str(self.writer_expected_earnings),
            "client_total_payable": str(self.client_total_payable),
            "calculated_at": datetime.now(UTC).isoformat(),
        }
        if extras:
            data.update(extras)
        return data


def calculate_price_breakdown(
    *,
    policy: PlatformPricingPolicy,
    pricing_model: str,
    base_price: Decimal,
    rate_per_unit: Decimal,
    minimum_order_amount: Decimal = Decimal("0.00"),
    page_count: int | None = None,
    word_count: int | None = None,
    estimated_hours: Decimal | None = None,
    complexity_level: str = ComplexityLevel.INTERMEDIATE.value,
    complexity_surcharges: dict[str, str] | None = None,
    deadline_at: datetime | None = None,
    urgency_surcharges: dict[str, str] | None = None,
    additional_charge: Decimal = Decimal("0.00"),
    discount_amount: Decimal = Decimal("0.00"),
    enforce_policy_bounds: bool = True,
    override_complexity_pct: Decimal | None = None,
    override_urgency_pct: Decimal | None = None,
    now: datetime | None = None,
) -> PriceBreakdown:
    """Compute server-side exact Decimal pricing breakdown under platform policy guardrails."""
    enabled_models = set(policy.enabled_pricing_models or [m.value for m in PricingModel])
    if pricing_model not in enabled_models:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Pricing model '{pricing_model}' is currently disabled by platform policy.",
        )

    base = to_money(base_price)
    rate = to_money(rate_per_unit)
    min_order = to_money(minimum_order_amount)
    extra = to_money(additional_charge)
    discount = to_money(discount_amount)

    if base < 0 or rate < 0 or min_order < 0 or extra < 0 or discount < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Prices, rates, surcharges, and discounts cannot be negative.",
        )

    if pricing_model == PricingModel.FIXED.value:
        quantity_amount = Decimal("0.00")
    elif pricing_model == PricingModel.PER_PAGE.value:
        units = Decimal(str(max(page_count or 0, 0)))
        quantity_amount = to_money(rate * units)
    elif pricing_model == PricingModel.PER_WORD.value:
        units = Decimal(str(max(word_count or 0, 0)))
        quantity_amount = to_money(rate * units)
    elif pricing_model == PricingModel.PER_HOUR.value:
        units = Decimal(str(estimated_hours or 0))
        quantity_amount = to_money(rate * units)
    elif pricing_model == PricingModel.CUSTOM_QUOTE.value:
        quantity_amount = Decimal("0.00")
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported pricing model: {pricing_model}",
        )

    # For pure CUSTOM_QUOTE with no quoted base amount yet (e.g. client estimate preview)
    if pricing_model == PricingModel.CUSTOM_QUOTE.value and base == 0 and extra == 0:
        return PriceBreakdown(
            estimate_available=False,
            pricing_model=pricing_model,
            currency=policy.currency,
            urgency_bucket=(
                determine_urgency_bucket(deadline_at, now=now) if deadline_at else "STANDARD"
            ),
            base_amount=Decimal("0.00"),
            quantity_amount=Decimal("0.00"),
            complexity_charge=Decimal("0.00"),
            urgency_charge=Decimal("0.00"),
            additional_charge=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            subtotal_amount=Decimal("0.00"),
            platform_commission_rate_pct=to_money(policy.commission_rate_pct),
            platform_commission_amount=Decimal("0.00"),
            writer_expected_earnings=Decimal("0.00"),
            client_total_payable=Decimal("0.00"),
        )

    working_base = base + quantity_amount

    # Complexity surcharge
    if override_complexity_pct is not None:
        complexity_pct = _parse_pct(
            override_complexity_pct,
            field_name="Complexity surcharge",
            max_pct=to_money(policy.max_complexity_surcharge_pct),
        )
    else:
        comp_map = complexity_surcharges or {}
        complexity_pct = _parse_pct(
            comp_map.get(complexity_level),
            field_name="Complexity surcharge",
            max_pct=to_money(policy.max_complexity_surcharge_pct),
        )
    complexity_charge = to_money(working_base * (complexity_pct / HUNDRED))

    # Urgency surcharge
    urgency_bucket = determine_urgency_bucket(deadline_at, now=now) if deadline_at else "STANDARD"
    if override_urgency_pct is not None:
        urgency_pct = _parse_pct(
            override_urgency_pct,
            field_name="Urgency surcharge",
            max_pct=to_money(policy.max_urgency_surcharge_pct),
        )
    else:
        urg_map = urgency_surcharges or {}
        urgency_pct = _parse_pct(
            urg_map.get(urgency_bucket),
            field_name="Urgency surcharge",
            max_pct=to_money(policy.max_urgency_surcharge_pct),
        )
    urgency_charge = to_money(working_base * (urgency_pct / HUNDRED))

    gross = to_money(working_base + complexity_charge + urgency_charge + extra)
    if min_order > 0 and gross < min_order:
        gross = min_order

    max_discount = to_money(gross * (to_money(policy.max_discount_pct) / HUNDRED))
    if discount > max_discount:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Discount ({discount}) exceeds platform maximum ({max_discount}).",
        )

    subtotal = to_money(gross - discount)

    if enforce_policy_bounds:
        min_p = to_money(policy.min_price)
        max_p = to_money(policy.max_price)
        if subtotal < min_p:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Calculated price ({subtotal} {policy.currency}) is below "
                    f"platform minimum ({min_p} {policy.currency})."
                ),
            )
        if subtotal > max_p:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Calculated price ({subtotal} {policy.currency}) exceeds "
                    f"platform maximum ({max_p} {policy.currency})."
                ),
            )

    comm_rate = to_money(policy.commission_rate_pct)
    comm_amount = to_money(subtotal * (comm_rate / HUNDRED))
    writer_earnings = to_money(subtotal - comm_amount)
    client_total = subtotal

    return PriceBreakdown(
        estimate_available=True,
        pricing_model=pricing_model,
        currency=policy.currency,
        urgency_bucket=urgency_bucket,
        base_amount=base,
        quantity_amount=quantity_amount,
        complexity_charge=complexity_charge,
        urgency_charge=urgency_charge,
        additional_charge=extra,
        discount_amount=discount,
        subtotal_amount=subtotal,
        platform_commission_rate_pct=comm_rate,
        platform_commission_amount=comm_amount,
        writer_expected_earnings=writer_earnings,
        client_total_payable=client_total,
    )


def estimate_from_vendor_pricing(
    *,
    policy: PlatformPricingPolicy,
    vendor_pricing: VendorServicePricing,
    page_count: int | None = None,
    word_count: int | None = None,
    estimated_hours: Decimal | None = None,
    complexity_level: str = ComplexityLevel.INTERMEDIATE.value,
    deadline_at: datetime | None = None,
) -> PriceBreakdown:
    """Estimate price strictly from stored vendor pricing + platform policy."""
    return calculate_price_breakdown(
        policy=policy,
        pricing_model=vendor_pricing.pricing_model,
        base_price=vendor_pricing.base_price,
        rate_per_unit=vendor_pricing.rate_per_unit,
        minimum_order_amount=vendor_pricing.minimum_order_amount,
        page_count=page_count,
        word_count=word_count,
        estimated_hours=estimated_hours,
        complexity_level=complexity_level,
        complexity_surcharges=vendor_pricing.complexity_surcharges,
        deadline_at=deadline_at,
        urgency_surcharges=vendor_pricing.urgency_surcharges,
        enforce_policy_bounds=(vendor_pricing.pricing_model != PricingModel.CUSTOM_QUOTE.value),
    )
