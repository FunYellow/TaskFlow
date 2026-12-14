from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["План", "В работе", "Готово"]
Priority = Literal["Низкий", "Средний", "Высокий"]


class Task(BaseModel):
    """Полная карточка без серверного идентификатора."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=1, max_length=100, strict=True)
    category_id: int = Field(gt=0, le=2**63 - 1, strict=True)
    priority: Priority = "Средний"
    status: Status = "План"
    due: Optional[date] = None


class Change(BaseModel):
    """Частичное обновление затрагивает только состояние."""

    model_config = ConfigDict(extra="forbid")
    status: Status
