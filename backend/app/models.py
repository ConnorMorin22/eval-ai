from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base

# database models

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)

    def __repr__(self) -> str:
        return f"User(id={self.id!r}, name={self.name!r})"
    