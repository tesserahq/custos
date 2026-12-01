from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi_pagination import Page
from fastapi_pagination.ext.sqlalchemy import paginate

from app.db import DbSession
from app.repositories.user_repository import UserRepository
from app.schemas.user import User

router = APIRouter(prefix="/service-accounts", tags=["Service Accounts"])


@router.get("", response_model=Page[User])
def list_service_accounts(
    db: DbSession,
    q: str | None = Query(
        default=None, description="Search by first_name, last_name, or email"
    ),
) -> Page[User]:
    """
    List all service accounts with pagination.

    Service accounts are users with service_account=True. Regular users are
    listed by ``GET /users``. Memberships and permission checks for a service
    account are available under ``/users/{user_id}/...``.
    """
    user_repository = UserRepository(db)
    query = user_repository.get_service_accounts_query(q=q)
    return paginate(query)


@router.get("/{service_account_id}", response_model=User)
def get_service_account(service_account_id: UUID, db: DbSession) -> User:
    """
    Retrieve a specific service account by ID.

    Raises 404 if the user is not found or is not a service account.
    """
    user = UserRepository(db).get_user(service_account_id)

    if user is None:
        raise HTTPException(status_code=404, detail="Service account not found")

    if not user.service_account:
        raise HTTPException(status_code=404, detail="User is not a service account")

    return User.model_validate(user)
