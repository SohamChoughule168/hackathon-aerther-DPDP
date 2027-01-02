"""Signed inbound ACK webhook receiver router."""
from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException, Request, status
from sqlalchemy import select

from app.core.deps import DbSessionDep, SecurityStoreDep, SettingsDep
from app.db.models import WebhookDelivery
from app.modules.audit.service import anchor_user_hash_root
from app.modules.webhooks.service import apply_verified_ack, verify_inbound_ack_request


router = APIRouter(prefix="/api/webhooks", tags=["Webhooks & Simulators"])


@router.post("/fiduciary-ack")
async def receive_fiduciary_ack(
    request: Request,
    db: DbSessionDep,
    settings: SettingsDep,
    sec_store: SecurityStoreDep,
    x_webhook_key_id: str | None = Header(default=None, alias="X-Webhook-Key-Id"),
    x_webhook_signature: str | None = Header(default=None, alias="X-Webhook-Signature"),
    x_webhook_id: str | None = Header(default=None, alias="X-Webhook-Id"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    raw_body = await request.body()
    ack = await verify_inbound_ack_request(
        db=db,
        settings=settings,
        sec_store=sec_store,
        raw_body=raw_body,
        x_webhook_key_id=x_webhook_key_id,
        x_webhook_signature=x_webhook_signature,
        x_webhook_id=x_webhook_id,
        idempotency_key=idempotency_key,
    )
    delivery = (
        await db.execute(
            select(WebhookDelivery).where(
                WebhookDelivery.correlation_id == ack.correlation_id
            )
        )
    ).scalar_one_or_none()
    if not delivery:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "DELIVERY_CORRELATION_NOT_FOUND",
                "message": "No outbox delivery matched the ACK correlation_id.",
            },
        )
    await apply_verified_ack(db, settings=settings, delivery=delivery, ack=ack)
    await db.commit()
    try:
        await anchor_user_hash_root(db, settings=settings, user_id=delivery.user_id)
        await db.commit()
    except Exception:
        await db.rollback()
    return {
        "status": "acknowledged",
        "correlation_id": ack.correlation_id,
        "simulator_tx_ref": ack.simulator_tx_ref,
        "is_simulated": True,
    }
