from .exceptions import TicketNotFoundError
from .schemas import Ticket


class TicketRepository:
    """Хранит тикеты в памяти; копии защищают от изменений извне."""

    def __init__(self) -> None:
        self._tickets: dict[int, Ticket] = {}
        self._next_id = 1

    def add(self, ticket: Ticket) -> Ticket:
        self._tickets[ticket.id] = ticket.model_copy(deep=True)
        return self.get(ticket.id)

    def get(self, ticket_id: int) -> Ticket:
        if ticket_id not in self._tickets:
            raise TicketNotFoundError(ticket_id)
        return self._tickets[ticket_id].model_copy(deep=True)

    def list_all(self) -> list[Ticket]:
        return [ticket.model_copy(deep=True) for ticket in self._tickets.values()]

    def update(self, ticket: Ticket) -> Ticket:
        self.get(ticket.id)
        self._tickets[ticket.id] = ticket.model_copy(deep=True)
        return self.get(ticket.id)

    def delete(self, ticket_id: int) -> None:
        self.get(ticket_id)
        del self._tickets[ticket_id]

    def next_id(self) -> int:
        ticket_id = self._next_id
        self._next_id += 1
        return ticket_id
