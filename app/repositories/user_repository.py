from typing import List, Optional
from uuid import UUID
from sqlalchemy import false, func, or_
from sqlalchemy.orm import Session, Query
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate, UserOnboard
from app.exceptions.user_conflict_error import UserConflictError
from datetime import datetime, timezone

from app.utils.db.filtering import apply_filters


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_user(self, user_id: UUID) -> Optional[User]:
        return self.db.query(User).filter(User.id == user_id).first()

    def get_user_by_email(self, email: str) -> Optional[User]:
        return self.db.query(User).filter(User.email == email).first()

    def get_user_by_external_id(self, external_id: str) -> Optional[User]:
        return self.db.query(User).filter(User.external_id == external_id).first()

    def get_user_by_id_or_external_id(self, id: str) -> User | None:
        try:
            uuid_id = UUID(str(id))
            return (
                self.db.query(User)
                .filter(or_(User.id == uuid_id, User.external_id == str(id)))
                .first()
            )
        except (ValueError, TypeError):
            # Not a valid UUID, only match on external_id
            return self.db.query(User).filter(User.external_id == str(id)).first()

    def get_users(self, skip: int = 0, limit: int = 100) -> List[User]:
        return self.db.query(User).offset(skip).limit(limit).all()

    def get_users_query(self, q: str | None = None) -> Query:
        """
        Get a query object for users (excluding service accounts) that can be
        used with pagination. Mirrors Identies' ``/users`` listing.

        If q is provided, results are filtered by a case-insensitive "contains"
        match on first_name, last_name, or email.

        Returns:
            Query: SQLAlchemy query object for users.
        """
        return self._list_query(service_account=False, q=q)

    def get_service_accounts_query(self, q: str | None = None) -> Query:
        """
        Get a query object for service accounts that can be used with pagination.
        Mirrors Identies' ``/service-accounts`` listing.

        If q is provided, results are filtered by a case-insensitive "contains"
        match on first_name, last_name, or email.

        Returns:
            Query: SQLAlchemy query object for service accounts.
        """
        return self._list_query(service_account=True, q=q)

    def _list_query(self, service_account: bool, q: str | None = None) -> Query:
        # Users synced before the flag existed have no value; treat them as regular users.
        query = self.db.query(User).filter(
            func.coalesce(User.service_account, false()) == service_account
        )

        q_normalized = (q or "").strip()
        if q_normalized:
            # Escape SQL LIKE wildcards so "john_doe" doesn't match "johnXdoe" etc.
            escaped = (
                q_normalized.replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            pattern = f"%{escaped}%"

            query = query.filter(
                or_(
                    User.first_name.ilike(pattern, escape="\\"),
                    User.last_name.ilike(pattern, escape="\\"),
                    User.email.ilike(pattern, escape="\\"),
                )
            )

        return query.order_by(User.updated_at.desc())

    def create_user(self, user: UserCreate) -> User:
        db_user = User(**user.model_dump())
        self.db.add(db_user)
        self.db.flush()
        self.db.refresh(db_user)
        return db_user

    def onboard_user(self, user: UserOnboard) -> User:
        if user.email:
            existing = self.get_user_by_email(user.email)
            if existing and (
                str(existing.id) != str(user.id)
                or existing.external_id != user.external_id
            ):
                raise UserConflictError(
                    f"Cannot onboard user with email {user.email}: an existing user "
                    f"{existing.id} (external_id={existing.external_id}) already has "
                    f"this email, but onboarding was requested with id={user.id} "
                    f"external_id={user.external_id}"
                )

        db_user = User(**user.model_dump())
        self.db.add(db_user)
        self.db.flush()
        self.db.refresh(db_user)
        return db_user

    def update_user(self, user_id: UUID, user: UserUpdate) -> Optional[User]:
        db_user = self.db.query(User).filter(User.id == user_id).first()
        if db_user:
            update_data = user.model_dump(exclude_unset=True)
            for key, value in update_data.items():
                setattr(db_user, key, value)
            self.db.flush()
            self.db.refresh(db_user)
        return db_user

    def delete_user(self, user_id: UUID) -> bool:
        db_user = self.db.query(User).filter(User.id == user_id).first()
        if db_user:
            self.db.delete(db_user)
            self.db.flush()
            return True
        return False

    def verify_user(self, user_id: UUID) -> Optional[User]:
        db_user = self.db.query(User).filter(User.id == user_id).first()
        if db_user:
            db_user.verified = True
            db_user.verified_at = datetime.now(timezone.utc)
            self.db.flush()
            self.db.refresh(db_user)
        return db_user

    def search(self, filters: dict) -> List[User]:
        """
        Search users based on dynamic filter criteria.

        Args:
            filters: A dictionary where keys are field names and values are either:
                - A direct value (e.g. {"email": "test@example.com"})
                - A dictionary with 'operator' and 'value' keys (e.g. {"email": {"operator": "ilike", "value": "%@example.com"}})

        Returns:
            List[User]: Filtered list of users matching the criteria.
        """
        query = self.db.query(User)
        query = apply_filters(query, User, filters)
        return query.all()
