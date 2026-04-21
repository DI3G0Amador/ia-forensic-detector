import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import Request

sys.path.append(str(Path(__file__).resolve().parents[2]))

from app.routers.payments import asaas_webhook


@pytest.mark.asyncio
async def test_asaas_webhook_idempotency() -> None:
    from app.routers import payments as payments_module

    await payments_module._PROCESSED_OPS.clear()

    async def mock_json():
        return {
            "event": "PAYMENT_RECEIVED",
            "payment": {
                "externalReference": "purch_123",
                "id": "pay_999",
                "status": "RECEIVED",
            },
        }

    async def mock_process_paid_purchase(client, purchase_id):
        await asyncio.sleep(0.02)
        return True

    mock_request = AsyncMock(spec=Request)
    mock_request.headers.get.return_value = "secret_valid_token"
    mock_request.json = mock_json

    with patch(
        "app.routers.payments.settings.ASAAS_WEBHOOK_TOKEN",
        "secret_valid_token",
    ), patch(
        "app.routers.payments._process_paid_purchase",
        new=AsyncMock(side_effect=mock_process_paid_purchase),
    ) as process_purchase:
        tasks = [asyncio.create_task(asaas_webhook(mock_request)) for _ in range(3)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    ignored_count = sum(
        1
        for result in results
        if isinstance(result, dict) and result.get("status") == "ok_ignored_duplicate"
    )
    success_count = sum(
        1 for result in results if isinstance(result, dict) and result.get("status") == "ok"
    )

    assert ignored_count == 2
    assert success_count == 1
    assert process_purchase.await_count == 1
