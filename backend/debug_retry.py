import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[2]))
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from app.core.exceptions import DomainError
from app.services.pocketbase_service import _PROCESSED_OPS, deduct_credit

async def debug_test():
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

    print("RESULTS:")
    for r in results:
        print(repr(r))

if __name__ == "__main__":
    asyncio.run(debug_test())
