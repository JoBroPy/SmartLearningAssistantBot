from sqlalchemy import Column, Integer, String, MetaData, ForeignKey, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

import datetime
from typing import Annotated

intpk = Annotated[int, mapped_column(primary_key=True, index=True)]
created_at = Annotated[datetime.datetime, mapped_column(server_default=text("TIMEZONE('utc', now())"))]
str_100 = Annotated[str, mapped_column(String(100), unique=True, index=True)]

class Base(DeclarativeBase):
    def __repr__(self):
        cols = []
        for col in self.__table__.columns.keys():
            cols.append(f"{col}={getattr(self, col)}")
        return f"<{self.__class__.__name__} {','.join(cols)}>"

class Users(Base):
    __tablename__ = "users"

    id : Mapped[intpk]
    user_id : Mapped[int]
    goal : Mapped[str_100]
    sphere : Mapped[str_100]
    hours_per_week : Mapped[created_at]
    format_preference: Mapped[str_100]