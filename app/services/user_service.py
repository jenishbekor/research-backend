from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.schemas.user import UserProfileUpdate


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = UserRepository(db)

    def get_me(self, current_user: User) -> User:
        return current_user

    def update_me(self, current_user: User, payload: UserProfileUpdate) -> User:
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return current_user

        updated_user = self.repo.update_profile(current_user, updates)
        self.db.commit()
        self.db.refresh(updated_user)
        return updated_user