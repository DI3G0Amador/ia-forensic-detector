import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from httpx import HTTPStatusError, Response

sys.path.append(str(Path(__file__).resolve().parents[2]))

from app.core.exceptions import DomainError
from app.services.pocketbase_service import get_or_create_subscription


@pytest.mark.asyncio
async def test_get_or_create_subscription_free_plan() -> None:
    mock_client = AsyncMock()
    
    sub_response = Response(
        status_code=200,
        json={
            "items": [],
        },
        request=AsyncMock(),
    )
    
    create_response = Response(
        status_code=200,
        json={
            "id": "sub_new_123",
        },
        request=AsyncMock(),
    )
    
    mock_client.get.return_value = sub_response
    mock_client.post.return_value = create_response
    
    with patch(
        "app.services.pocketbase_service._get_admin_token",
        new=AsyncMock(return_value="admin_token"),
    ):
        sub_id, plan, credits, reports = await get_or_create_subscription(
            mock_client, "user_123", "Bearer valid_token"
        )
    
    assert sub_id == "sub_new_123"
    assert plan == "free"
    assert credits == 3
    assert reports == 0


@pytest.mark.asyncio
async def test_get_or_create_subscription_existing_plan() -> None:
    mock_client = AsyncMock()
    
    sub_response = Response(
        status_code=200,
        json={
            "items": [
                {
                    "id": "sub_456",
                    "plan_type": "pro",
                    "credits_remaining": 10,
                    "reports_remaining": 5,
                    "expires_at": "2026-12-31T23:59:59Z",
                    "updated": "2026-04-20T12:00:00Z",
                }
            ]
        },
        request=AsyncMock(),
    )
    
    mock_client.get.return_value = sub_response
    
    with patch(
        "app.services.pocketbase_service._get_admin_token",
        new=AsyncMock(return_value="admin_token"),
    ):
        sub_id, plan, credits, reports = await get_or_create_subscription(
            mock_client, "user_123", "Bearer valid_token"
        )
    
    assert sub_id == "sub_456"
    assert plan == "pro"
    assert credits == 10
    assert reports == 5


@pytest.mark.asyncio
async def test_get_or_create_subscription_expired_renews() -> None:
    mock_client = AsyncMock()
    
    sub_response = Response(
        status_code=200,
        json={
            "items": [
                {
                    "id": "sub_456",
                    "plan_type": "pro",
                    "credits_remaining": 0,
                    "reports_remaining": 0,
                    "expires_at": "2025-01-01T00:00:00Z",
                    "updated": "2025-01-01T00:00:00Z",
                }
            ]
        },
        request=AsyncMock(),
    )
    
    patch_response = Response(
        status_code=200,
        json={"id": "sub_456", "credits_remaining": 3},
        request=AsyncMock(),
    )
    
    mock_client.get.return_value = sub_response
    mock_client.patch.return_value = patch_response
    
    with patch(
        "app.services.pocketbase_service._get_admin_token",
        new=AsyncMock(return_value="admin_token"),
    ):
        sub_id, plan, credits, reports = await get_or_create_subscription(
            mock_client, "user_123", "Bearer valid_token"
        )
    
    assert plan == "pro"
    assert credits == 0
    assert reports == 0


@pytest.mark.asyncio
async def test_get_or_create_subscription_network_error() -> None:
    mock_client = AsyncMock()
    mock_client.get.side_effect = Exception("Connection refused")
    
    with patch(
        "app.services.pocketbase_service._get_admin_token",
        new=AsyncMock(return_value="admin_token"),
    ):
        with pytest.raises(DomainError) as exc_info:
            await get_or_create_subscription(
                mock_client, "user_123", "Bearer valid_token"
            )
    
    assert exc_info.value.code == "SUBSCRIPTION_INTERNAL_ERROR"


@pytest.mark.asyncio
async def test_get_or_create_subscription_400_error() -> None:
    mock_client = AsyncMock()
    
    error_response = Response(
        status_code=400,
        json={"message": "Bad request"},
        request=AsyncMock(),
    )
    http_error = HTTPStatusError(
        "400 Bad Request",
        request=AsyncMock(),
        response=error_response,
    )
    mock_client.get.side_effect = http_error
    
    with patch(
        "app.services.pocketbase_service._get_admin_token",
        new=AsyncMock(return_value="admin_token"),
    ):
        with pytest.raises(DomainError) as exc_info:
            await get_or_create_subscription(
                mock_client, "user_123", "Bearer valid_token"
            )
    
    assert exc_info.value.code == "SUBSCRIPTION_INTERNAL_ERROR"