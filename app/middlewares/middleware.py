from abc import ABC, abstractmethod
from app.view_models import HTTPRequest

class NextCallable:
    pass

class Middleware(ABC):

    @abstractmethod
    async def dispatch(
        self,
        request: HTTPRequest,
        next: callable
    ):

        pass