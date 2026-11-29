from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.core.security import get_current_user
from app.models.user import STORE_MANAGEMENT_ROLES, User, UserRole
from app.services.store_service import StoreService


def require_roles(
    current_user: User,
    *roles: UserRole,
) -> None:

    if current_user.role not in roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied",
        )


def admin_required(
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
) -> User:

    require_roles(
        current_user,
        UserRole.ADMIN,
    )

    return current_user


def manager_required(
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
    db: Session = Depends(get_db),
) -> User:

    require_roles(current_user, *STORE_MANAGEMENT_ROLES)

    if current_user.store_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Manager must be assigned to a store",
        )
    try:
        StoreService.get_active_store(db, current_user.store_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Manager must be assigned to an active store",
        ) from exc

    return current_user


def courier_required(
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
) -> User:

    require_roles(
        current_user,
        UserRole.COURIER,
    )

    return current_user