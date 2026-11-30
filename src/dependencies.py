from fastapi import Depends
from .config import Settings, get_settings
from .repository import TicketRepository
from .service import TicketService

_repository = TicketRepository()


def get_repository() -> TicketRepository:
    return _repository


def get_service(repository: TicketRepository = Depends(get_repository),
                settings: Settings = Depends(get_settings)) -> TicketService:
    return TicketService(repository, settings)
