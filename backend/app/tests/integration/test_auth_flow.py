import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from httpx import HTTPStatusError, Response

sys.path.append(str(Path(__file__).resolve().parents[2]))

from app.core.exceptions import DomainError
from app.services.pocketbase_service import authenticate_user


@pytest.mark.asyncio
async def test_authenticate_user_with_valid_token_returns_user_id() -> None:
    mock_client = AsyncMock()
    
    mock_response = Response(
        status_code=200,
        json={
            "record": {"id": "user_123", "email": "test@example.com"}
        },
        request=AsyncMock(),
    )
    mock_client.post.return_value = mock_response
    
    user_id = await authenticate_user(mock_client, "Bearer valid_token")
    
    assert user_id == "user_123"
    mock_client.post.assert_called_once()


@pytest.mark.asyncio
async def test_authenticate_user_with_invalid_token_raises_domain_error() -> None:
    mock_client = AsyncMock()
    
    mock_response = Response(
        status_code=401,
        json={"message": "Invalid token"},
        request=AsyncMock(),
    )
    http_error = HTTPStatusError(
        "401 Unauthorized",
        request=AsyncMock(),
        response=mock_response,
    )
    mock_client.post.side_effect = http_error
    
    with pytest.raises(DomainError) as exc_info:
        await authenticate_user(mock_client, "Bearer invalid_token")
    
    assert exc_info.value.code == "AUTH_INVALID_TOKEN"
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_authenticate_user_with_expired_token_raises_domain_error() -> None:
    mock_client = AsyncMock()
    
    mock_response = Response(
        status_code=401,
        json={"message": "Token expired"},
        request=AsyncMock(),
    )
    http_error = HTTPStatusError(
        "401 Unauthorized",
        request=AsyncMock(),
        response=mock_response,
    )
    mock_client.post.side_effect = http_error
    
    with pytest.raises(DomainError) as exc_info:
        await authenticate_user(mock_client, "Bearer expired_token")
    
    assert exc_info.value.code == "AUTH_INVALID_TOKEN"
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_authenticate_user_network_error_raises_internal_error() -> None:
    mock_client = AsyncMock()
    mock_client.post.side_effect = Exception("Connection refused")
    
    with pytest.raises(DomainError) as exc_info:
        await authenticate_user(mock_client, "Bearer any_token")
    
    assert exc_info.value.code == "AUTH_INTERNAL_ERROR"
    assert exc_info.value.status_code == 500


@pytest.mark.asyncio
async def test_authenticate_user_other_http_error_raises_refresh_failed() -> None:
    mock_client = AsyncMock()
    
    mock_response = Response(
        status_code=400,
        json={"message": "Bad request"},
        request=AsyncMock(),
    )
    http_error = HTTPStatusError(
        "400 Bad Request",
        request=AsyncMock(),
        response=mock_response,
    )
    mock_client.post.side_effect = http_error
    
    with pytest.raises(DomainError) as exc_info:
        await authenticate_user(mock_client, "Bearer some_token")
    
    assert exc_info.value.code == "AUTH_REFRESH_FAILED"
    assert exc_info.value.status_code == 400