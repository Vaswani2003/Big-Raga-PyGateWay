from contextlib import asynccontextmanager
from typing import Protocol
from typing_extensions import runtime_checkable

@runtime_checkable
class SummonableLifeCycle(Protocol):
    """
    Protocol for defining lifecycle events in the RagaServer.
    Classes implementing this protocol must provide async context manager methods
    for handling startup and shutdown events.

    Methods:
        __aenter__: Async method called on entering the context, used for startup logic.
        __aexit__: Async method called on exiting the context, used for shutdown logic.
    """

    async def async_summon(self) -> None:
        """
        Async method to be called when entering the context.
        Should contain logic to be executed during server startup.

        Returns:
            None
        """
        ...

    async def async_dissolve(self) -> None:
        """
        Async method to be called when exiting the context.
        Should contain logic to be executed during server shutdown.

        Args:
            exc_type: Exception type if an exception occurred, else None.
            exc_val: Exception value if an exception occurred, else None.
            exc_tb: Traceback object if an exception occurred, else None.

        Returns:
            None
        """
        ...


@asynccontextmanager
async def RagaLifeCycle(
    SummonableLifeCycleInstance: SummonableLifeCycle | None = None
):
    """
    Context manager for handling application lifecycle events.

    Args:
        SummonableLifeCycleInstance (SummonableLifeCycle | None): An instance of a class implementing the SummonableLifeCycle protocol.

    Yields:
        None

    """
    try:
        if SummonableLifeCycleInstance:
            await SummonableLifeCycleInstance.async_summon()

        yield
    finally:
        if SummonableLifeCycleInstance:
            await SummonableLifeCycleInstance.async_dissolve()