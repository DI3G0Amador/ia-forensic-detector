import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.append(str(Path(__file__).resolve().parents[2]))

from app.core.exceptions import DomainError
from app.services.pocketbase_service import _PROCESSED_OPS, deduct_credit


@pytest.mark.asyncio
async def test_deduct_credit_atomicity_with_lock() -> None:
    await _PROCESSED_OPS.clear()
    mock_client = AsyncMock()
    db_state = {"credits_remaining": 1}

    async def mock_get(*args, **kwargs):
        await asyncio.sleep(0.01)
        response = MagicMock()
        response.raise_for_status = MagicMock()
        response.json = lambda: {"credits_remaining": db_state["credits_remaining"]}
        return response

    async def mock_patch(*args, **kwargs):
        db_state["credits_remaining"] = kwargs["json"]["credits_remaining"]
        response = MagicMock()
        response.raise_for_status = MagicMock()
        return response

    mock_client.get.side_effect = mock_get
    mock_client.patch.side_effect = mock_patch

    with patch(
        "app.services.pocketbase_service._get_admin_token",
        new=AsyncMock(return_value="admin-token"),
    ):
        tasks = [
            asyncio.create_task(deduct_credit(mock_client, "sub_123", "Bearer fake"))
            for _ in range(3)
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    success_count = sum(1 for result in results if result is None)
    insufficient_count = sum(
        1
        for result in results
        if isinstance(result, DomainError) and result.code == "INSUFFICIENT_CREDITS"
    )

    assert success_count == 1
    assert insufficient_count == 2
    assert db_state["credits_remaining"] == 0


@pytest.mark.asyncio
async def test_deduct_credit_idempotency_key() -> None:
    await _PROCESSED_OPS.clear()
    mock_client = AsyncMock()

    read_response = MagicMock()
    read_response.raise_for_status = MagicMock()
    read_response.json.return_value = {"credits_remaining": 1}
    mock_client.get.return_value = read_response

    patch_response = MagicMock()
    patch_response.raise_for_status = MagicMock()
    mock_client.patch.return_value = patch_response

    with patch(
        "app.services.pocketbase_service._get_admin_token",
        new=AsyncMock(return_value="admin-token"),
    ):
        await deduct_credit(
            mock_client,
            "sub_idempotent",
            "Bearer f",
            operation_key="req_555",
        )
        await deduct_credit(
            mock_client,
            "sub_idempotent",
            "Bearer f",
            operation_key="req_555",
        )

    assert mock_client.get.call_count == 1
    assert mock_client.patch.call_count == 1
