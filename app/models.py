from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    email: str = Field(default="", index=True)
    hashed_password: str
    display_name: str


class Category(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True)
    icon: str = ""
    sort_order: int = 0


class Rule(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    category_id: int = Field(foreign_key="category.id")
    title: str
    description: str = ""
    created_by: str
    updated_by: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: Optional[datetime] = None
    vote_1_by: Optional[str] = None
    vote_1: Optional[str] = None
    vote_1_at: Optional[datetime] = None
    vote_2_by: Optional[str] = None
    vote_2: Optional[str] = None
    vote_2_at: Optional[datetime] = None
    feedback: Optional[str] = None
    feedback_by: Optional[str] = None
    feedback_at: Optional[datetime] = None

    def get_user_vote(self, username: str) -> Optional[str]:
        if self.vote_1_by == username:
            return self.vote_1
        if self.vote_2_by == username:
            return self.vote_2
        return None

    def overall_status(self) -> str:
        if self.vote_1 == "approved" and self.vote_2 == "approved":
            return "approved"
        if self.vote_1 == "rejected" or self.vote_2 == "rejected":
            return "rejected"
        return "pending"

    def approve_count(self) -> int:
        count = 0
        if self.vote_1 == "approved":
            count += 1
        if self.vote_2 == "approved":
            count += 1
        return count
