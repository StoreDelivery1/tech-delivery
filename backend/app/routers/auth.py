from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user
from app.core.telegram_auth import TelegramAuthError, validate_init_data
from app.dependencies import get_db
from app.models.user import User
from app.schemas.auth import TelegramLoginRequest, TokenResponse
from app.schemas.user import UserResponse
from app.services.auth_service import AuthService

router = APIRouter(
    prefix="/auth",
    tags=["Auth"],
)


@router.post(
    "/telegram",
    response_model=TokenResponse,
)
def telegram_login(
    payload: TelegramLoginRequest,
    db: Session = Depends(get_db),
):
    """Exchange signed Telegram Mini App initData for an API token."""
    try:
        telegram_user = validate_init_data(
            payload.init_data,
            settings.BOT_TOKEN,
            settings.WEBAPP_INIT_DATA_MAX_AGE_SECONDS,
        )
    except TelegramAuthError:
        raise HTTPException(status_code=401, detail="Invalid Telegram data")

    return AuthService.login(
        db=db,
        telegram_id=int(telegram_user["id"]),
    )


@router.get(
    "/me",
    response_model=UserResponse,
)
def me(
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
):
    return current_user
