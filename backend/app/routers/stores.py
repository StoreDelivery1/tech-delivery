from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.permissions import admin_required
from app.core.security import get_current_user
from app.dependencies import get_db
from app.models.user import User
from app.schemas.store import StoreCreate, StoreResponse
from app.services.store_service import StoreService

router = APIRouter(
    prefix="/stores",
    tags=["Stores"],
)


@router.get(
    "/",
    response_model=list[StoreResponse],
)
def get_stores(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return StoreService.get_stores(db)


@router.get(
    "/{store_id}",
    response_model=StoreResponse,
)
def get_store(
    store_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return StoreService.get_store(
            db,
            store_id,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.post(
    "/",
    response_model=StoreResponse,
)
def create_store(
    store: StoreCreate,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        return StoreService.create_store(db, store)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch(
    "/{store_id}",
    response_model=StoreResponse,
)
def update_store(
    store_id: int,
    store: StoreCreate,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        return StoreService.update_store(
            db,
            store_id,
            store,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
                if str(e) == "Store not found"
                else status.HTTP_409_CONFLICT
            ),
            detail=str(e),
        )


@router.delete(
    "/{store_id}",
)
def delete_store(
    store_id: int,
    current_user: User = Depends(admin_required),
    db: Session = Depends(get_db),
):
    try:
        StoreService.delete_store(
            db,
            store_id,
        )

        return {
            "message": "Store deleted successfully",
        }

    except ValueError as e:
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
                if str(e) == "Store not found"
                else status.HTTP_409_CONFLICT
            ),
            detail=str(e),
        ) from e