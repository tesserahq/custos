from fastapi import APIRouter, Depends, Query
from app.db import DbSession
from app.repositories.user_repository import UserRepository
from app.repositories.membership_repository import MembershipRepository
from app.repositories.casbin_repository import get_casbin_repository
from app.schemas.user import User, PermissionCheckRequest, PermissionCheckResponse
from app.schemas.membership import Membership
from fastapi_pagination import Page
from fastapi_pagination.ext.sqlalchemy import paginate
from app.routers.utils.dependencies import get_user_by_id
from app.core.logging_config import get_logger

router = APIRouter(prefix="/users", tags=["User"])
logger = get_logger()


@router.get("/", response_model=Page[User])
def list_users(
    db: DbSession,
    q: str | None = Query(
        default=None, description="Search by first_name, last_name, or email"
    ),
) -> Page[User]:
    """
    List all users (excluding service accounts) with pagination.

    Service accounts are listed by ``GET /service-accounts``.

    Returns a paginated response using fastapi-pagination.
    """
    user_repository = UserRepository(db)
    query = user_repository.get_users_query(q=q)
    return paginate(query)


@router.get("/{user_id}", response_model=User)
def get_user(user: User = Depends(get_user_by_id)) -> User:
    """
    Retrieve a specific user by ID.

    Raises 404 if the user is not found.
    """
    return user


@router.get("/{user_id}/memberships", response_model=Page[Membership])
def list_user_memberships(
    db: DbSession, user: User = Depends(get_user_by_id)
) -> Page[Membership]:
    """
    List all memberships for a specific user with pagination.

    Raises 404 if the user is not found.
    Returns a paginated response using fastapi-pagination.
    """
    membership_repository = MembershipRepository(db)
    query = membership_repository.get_memberships_by_user_query(user.id)
    return paginate(query)


@router.post("/{user_id}/permission-checks", response_model=PermissionCheckResponse)
def check_user_permission(
    request: PermissionCheckRequest,
    user: User = Depends(get_user_by_id),
) -> PermissionCheckResponse:
    """
    Check if a user has permission to perform an action on a resource.

    This endpoint evaluates authorization using Casbin policies and returns
    a clear allow/deny decision with context.

    Args:
        user: The user to check permissions for (from path parameter)
        request: Permission check request containing resource, action, and domain

    Returns:
        PermissionCheckResponse with the authorization decision

    Raises:
        404 if the user is not found
    """
    casbin_repository = get_casbin_repository()

    # Use domain from request or default to "*"
    domain = request.domain if request.domain is not None else "*"

    # Perform authorization check
    allowed = casbin_repository.authorize(
        user_id=str(user.id),
        action=request.action,
        resource=request.resource,
        domain=domain,
    )

    # Build response
    response = PermissionCheckResponse(
        allowed=allowed,
        user_id=user.id,
        resource=request.resource,
        action=request.action,
        domain=domain,
        reason=None if allowed else "Access denied by policy",
    )

    logger.info(
        "Permission check result",
        extra={
            "user_id": str(user.id),
            "action": request.action,
            "resource": request.resource,
            "domain": domain,
            "allowed": allowed,
        },
    )

    return response
