from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator
import aiosqlite


class AdBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1, max_length=1000)
    owner: str = Field(..., min_length=1, max_length=100)

    @field_validator('title', 'description', 'owner')
    @classmethod
    def not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError('Поле не может быть пустым')
        return v.strip()


class AdCreate(AdBase):
    pass


class AdUpdate(AdBase):
    pass


class AdPartialUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, min_length=1, max_length=1000)
    owner: Optional[str] = Field(None, min_length=1, max_length=100)

    @field_validator('title', 'description', 'owner')
    @classmethod
    def not_empty_if_provided(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError('Поле не может быть пустым')
        return v.strip() if v is not None else v


class AdResponse(AdBase):
    id: int
    created_at: datetime


async def init_db(db_path: str = "ads.db") -> None:
    async with aiosqlite.connect(db_path) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS ads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                owner TEXT NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()
