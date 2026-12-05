"""eSewa ePay v2 and Khalti ePayment (KPG-2) gateway adapters.

Two different unit systems, one rule: the amount sent to the gateway is derived
from the stored bill, and the amount that comes back is compared to it before
anything is marked paid.

* **eSewa** signs ``total_amount,transaction_uuid,product_code`` with
  HMAC-SHA256 (base64) and takes rupees as a two-decimal string. A redirect is a
  claim; ``GET transactions/status`` is the evidence.
* **Khalti** takes paisa, authenticates with ``Authorization: Key <secret>`` and
  requires a server-side ``/epayment/lookup/`` before fulfilment.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from typing import Any

import httpx

from app.core.config import settings

HTTP_TIMEOUT_SECONDS = 10.0


class GatewayError(RuntimeError):
    """A gateway call failed or returned something unusable."""


# ---------------------------------------------------------------------------
# eSewa
# ---------------------------------------------------------------------------
def esewa_signature(
    *, total_amount: str, transaction_uuid: str, product_code: str, secret_key: str
) -> str:
    """base64(HMAC_SHA256(secret, "total_amount=..,transaction_uuid=..,product_code=.."))."""
    message = (
        f"total_amount={total_amount},"
        f"transaction_uuid={transaction_uuid},"
        f"product_code={product_code}"
    )
    digest = hmac.new(
        secret_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).digest()
    return base64.b64encode(digest).decode("ascii")


def esewa_form_fields(
    *,
    amount: str,
    tax_amount: str,
    service_charge: str,
    total_amount: str,
    transaction_uuid: str,
    product_code: str,
    secret_key: str,
    success_url: str,
    failure_url: str,
) -> dict[str, str]:
    """All v2 form fields, including the signature over the signed subset."""
    signed_field_names = "total_amount,transaction_uuid,product_code"
    return {
        "amount": amount,
        "tax_amount": tax_amount,
        "product_service_charge": service_charge,
        "product_delivery_charge": "0.00",
        "total_amount": total_amount,
        "transaction_uuid": transaction_uuid,
        "product_code": product_code,
        "success_url": success_url,
        "failure_url": failure_url,
        "signed_field_names": signed_field_names,
        "signature": esewa_signature(
            total_amount=total_amount,
            transaction_uuid=transaction_uuid,
            product_code=product_code,
            secret_key=secret_key,
        ),
    }


def verify_esewa_signature(payload: dict[str, Any], *, secret_key: str) -> bool:
    """Verify the HMAC on an eSewa success callback.

    eSewa signs the fields it lists in ``signed_field_names``; a redirect is
    still only a claim, so the status endpoint remains authoritative. This check
    rejects a tampered or unsigned callback before it is used to pick a payment
    reference.
    """
    signed_fields = str(payload.get("signed_field_names") or "").strip()
    signature = str(payload.get("signature") or "").strip()
    if not signed_fields or not signature:
        return False

    names = [name for name in signed_fields.split(",") if name]
    if not names:
        return False
    message = ",".join(f"{name}={payload.get(name, '')}" for name in names)
    digest = hmac.new(
        secret_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).digest()
    expected = base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected, signature)


def decode_esewa_callback(data: str) -> dict[str, Any]:
    """Decode the base64 ``?data=`` payload eSewa appends to ``success_url``."""
    import json

    try:
        decoded = base64.b64decode(data, validate=True).decode("utf-8")
        payload = json.loads(decoded)
    except (ValueError, UnicodeDecodeError) as exc:
        raise GatewayError("Malformed eSewa callback payload") from exc
    if not isinstance(payload, dict):
        raise GatewayError("Malformed eSewa callback payload")
    return payload


async def esewa_status(
    *, product_code: str, total_amount: str, transaction_uuid: str
) -> dict[str, Any]:
    """Server-to-server verification — the only source of truth for payment."""
    params = {
        "product_code": product_code,
        "total_amount": total_amount,
        "transaction_uuid": transaction_uuid,
    }
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
            response = await client.get(settings.esewa_status_url, params=params)
    except httpx.HTTPError as exc:
        raise GatewayError("eSewa status check is unreachable") from exc

    if response.status_code >= 400:
        raise GatewayError(f"eSewa status check failed ({response.status_code})")
    try:
        payload = response.json()
    except ValueError as exc:
        raise GatewayError("eSewa status check returned invalid JSON") from exc
    if not isinstance(payload, dict):
        raise GatewayError("eSewa status check returned an unexpected payload")
    return payload


# ---------------------------------------------------------------------------
# Khalti
# ---------------------------------------------------------------------------
def khalti_headers(secret_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Key {secret_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


async def khalti_initiate(secret_key: str, payload: dict[str, Any]) -> dict[str, Any]:
    url = f"{settings.khalti_base_url.rstrip('/')}/epayment/initiate/"
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
            response = await client.post(
                url, json=payload, headers=khalti_headers(secret_key)
            )
    except httpx.HTTPError as exc:
        raise GatewayError("Khalti is unreachable") from exc

    if response.status_code >= 400:
        raise GatewayError(f"Khalti initiate failed ({response.status_code})")
    try:
        data = response.json()
    except ValueError as exc:
        raise GatewayError("Khalti initiate returned invalid JSON") from exc
    if not isinstance(data, dict) or not data.get("pidx") or not data.get("payment_url"):
        raise GatewayError("Khalti initiate response is missing pidx or payment_url")
    return data


async def khalti_lookup(secret_key: str, pidx: str) -> dict[str, Any]:
    url = f"{settings.khalti_base_url.rstrip('/')}/epayment/lookup/"
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT_SECONDS) as client:
            response = await client.post(
                url, json={"pidx": pidx}, headers=khalti_headers(secret_key)
            )
    except httpx.HTTPError as exc:
        raise GatewayError("Khalti lookup is unreachable") from exc

    if response.status_code >= 400:
        # Khalti answers 400 for "User canceled" and "Expired" but still puts
        # the status in the body. That is a definitive answer about the attempt,
        # not an outage, so it must reach the caller instead of a 502.
        try:
            rejected = response.json()
        except ValueError:
            rejected = None
        if isinstance(rejected, dict) and str(rejected.get("status") or "") in {
            "Completed",
            "Pending",
            "Initiated",
            "User canceled",
            "Expired",
            "Refunded",
        }:
            return rejected
        detail = ""
        if isinstance(rejected, dict):
            detail = str(rejected.get("detail") or rejected.get("error_key") or "")
        raise GatewayError(
            f"Khalti lookup failed ({response.status_code})"
            + (f": {detail}" if detail else "")
        )
    try:
        data = response.json()
    except ValueError as exc:
        raise GatewayError("Khalti lookup returned invalid JSON") from exc
    if not isinstance(data, dict):
        raise GatewayError("Khalti lookup returned an unexpected payload")
    return data
