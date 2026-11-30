from datetime import datetime, timezone

from .config import Settings
from .exceptions import InvalidStatusTransitionError, InvalidTicketUpdateError
from .repository import TicketRepository
from .schemas import (ALLOWED_TRANSITIONS, Priority, Ticket, TicketCreate,
                      TicketPage, TicketStatus, TicketUpdate)


class TicketService:
    """Правила создания, изменения, сортировки и пагинации тикетов."""

    def __init__(self, repository: TicketRepository, settings: Settings) -> None:
        self._repository = repository
        self._settings = settings

    def create_ticket(self, payload: TicketCreate) -> Ticket:
        ticket = Ticket(id=self._repository.next_id(), **payload.model_dump(),
                        status=TicketStatus.open,
                        created_at=datetime.now(timezone.utc))
        return self._repository.add(ticket)

    def get_ticket(self, ticket_id: int) -> Ticket:
        return self._repository.get(ticket_id)

    def list_tickets(self, sort_by: str, order: str, page: int,
                     page_size: int | None) -> TicketPage:
        size = min(page_size if page_size is not None
                   else self._settings.default_page_size,
                   self._settings.max_page_size)
        tickets = self._repository.list_all()
        ranks = {priority: rank for rank, priority in enumerate(Priority)}
        if sort_by == "priority":
            key = lambda ticket: ranks[ticket.priority]
        else:
            key = lambda ticket: ticket.created_at
        tickets.sort(key=key, reverse=order == "desc")
        start = (page - 1) * size
        return TicketPage(items=tickets[start:start + size], total=len(tickets),
                          page=page, page_size=size)

    def update_ticket(self, ticket_id: int, changes: TicketUpdate) -> Ticket:
        ticket = self._repository.get(ticket_id)
        data = changes.model_dump(exclude_unset=True)
        for field in ("priority", "status"):
            if field in data and data[field] is None:
                raise InvalidTicketUpdateError(f"Поле {field} не может быть null")
        if "status" in data:
            target = data["status"]
            if target not in ALLOWED_TRANSITIONS[ticket.status]:
                raise InvalidStatusTransitionError(ticket.status, target)
        updated = Ticket.model_validate({**ticket.model_dump(), **data})
        return self._repository.update(updated)

    def delete_ticket(self, ticket_id: int) -> None:
        self._repository.delete(ticket_id)
