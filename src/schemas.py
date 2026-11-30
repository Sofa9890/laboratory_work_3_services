"""Контракт тикета.
Создание: title обязателен (min_length=1), description и assignee необязательны,
priority по умолчанию normal. Сервер задаёт id, created_at (UTC), status=open.
Приоритеты: low, normal, high, urgent. Статусы: open, in_progress, resolved, closed.
PATCH меняет только переданные description, priority, assignee, status;
id, title, created_at не меняются. description и assignee можно очистить null;
null для priority/status отклоняется с 422. Пустой PATCH ничего не меняет.
Переходы: open -> in_progress; in_progress -> resolved/open;
resolved -> closed/in_progress; closed -> никуда. Повтор статуса тоже запрещён.
Список: sort_by=created_at, order=desc; также сортировка priority по важности.
page=1; page_size по умолчанию 5, максимум 20 (из Settings).
Отсутствующий тикет: 404. Запрещённый переход: 409. Невалидный запрос: 422.
"""
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field

class Priority(str, Enum):
    low = "low"
    normal = "normal"
    high = "high"
    urgent = "urgent"


class TicketStatus(str, Enum):
    open = "open"
    in_progress = "in_progress"
    resolved = "resolved"
    closed = "closed"


ALLOWED_TRANSITIONS: dict[TicketStatus, set[TicketStatus]] = {
    TicketStatus.open: {TicketStatus.in_progress},
    TicketStatus.in_progress: {TicketStatus.resolved, TicketStatus.open},
    TicketStatus.resolved: {TicketStatus.closed, TicketStatus.in_progress},
    TicketStatus.closed: set(),
}


class TicketCreate(BaseModel):
    title: str = Field(min_length=1)
    description: str | None = None
    priority: Priority = Priority.normal
    assignee: str | None = None


class TicketUpdate(BaseModel):
    description: str | None = None
    priority: Priority | None = None
    assignee: str | None = None
    status: TicketStatus | None = None


class Ticket(BaseModel):
    id: int
    title: str
    description: str | None
    priority: Priority
    status: TicketStatus
    assignee: str | None
    created_at: datetime


class TicketPage(BaseModel):
    items: list[Ticket]
    total: int
    page: int
    page_size: int
