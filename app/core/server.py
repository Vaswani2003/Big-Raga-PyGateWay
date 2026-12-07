import asyncio
import signal
import sys
from typing import Optional
from app.services import RagaRequestPipeline, Router
from app.core.easter_egg import DivergencyOfTheDivineGeneral
from . import (
    RagaLifeCycle, 
    SummonableLifeCycle,
    BigLogger,  
    OSPlatform, 
    get_core_settings
)

logger = BigLogger(__name__)
settings = get_core_settings()

class RagaServer:

    __slots__ = (
        'host',
        'port',
        'title',
        'description',
        'life_cycle',
        'router',
        '_shutdown_event',
        'server_'
    )

    def __init__(
            self,
            host: str = '0.0.0.0',
            port: int = 8000,
            title="Eight-Handled Sword Divergent Sila Divine General BigRaga",
            description="A server framework summoned for workloads beyond human comprehension.",
            life_cycle: Optional[SummonableLifeCycle] = None,
            router: Optional[Router] = None
    ):
        self.host: str = host
        self.port: int = port
        self.title: str = title
        self.description: str = description
        self.life_cycle: Optional[SummonableLifeCycle]  = life_cycle
        self.router: Optional[Router] = router
        self._shutdown_event: asyncio.Event = asyncio.Event()
        self.server_ = None

    def include_router(self, router: Router) -> None:
        if self.router is None:
            self.router = Router()
        self.router.include_router(router)

    def stop(self):
        """

        Signal the server to stop.

        """

        logger.warning("Shutdown signal received.")
        self._shutdown_event.set()

    @logger.error_decorator()
    async def init_server(self):
        """
        Framework startup hook. Starts the HTTP server and binds it to the configured host and port.
        """
        try:
            exec(DivergencyOfTheDivineGeneral())
            client_handler = RagaRequestPipeline(router=self.router)
            self.server_ = await asyncio.start_server(
                client_connected_cb=client_handler.handle_client,
                host=self.host,
                port=self.port
            )
            logger.info(f"Server started successfully at {self.host}:{self.port}")

        except Exception as e:
            raise RuntimeError(f"Failed to start server: {str(e)}")


    @logger.error_decorator()
    async def shut_server(self):
        """
        Framework shutdown hook. Closes the HTTP server and waits for all connections to close.
        """
        if self.server_:
            self.server_.close()
            await self.server_.wait_closed()
            logger.info(f"Server shutdown complete")
        else:
            logger.info("Server shutdown hook complete")

    async def run(self):
        """
        
        Main server loop. Handles startup, shutdown, and lifecycle events.
        Asynchronously waits for shutdown signal and ensures proper cleanup on exit.

        Args:
            None

        Returns:
            None

        """

        try:
            self._shutdown_event.clear()
            logger.info(f"{self.title}")
            logger.info(f"{self.description}")
            logger.info(f"Starting server at {self.host}:{self.port}")

            running_loop = asyncio.get_running_loop()
            if sys.platform != OSPlatform.WIN32.value:
                for sig in (signal.SIGINT, signal.SIGTERM):
                    running_loop.add_signal_handler(sig, self.stop)

            async with RagaLifeCycle(self.life_cycle):
                await self.init_server()
                logger.info("Server is running... Press Ctrl+C to stop.")

                await self._shutdown_event.wait()
                logger.info("Shutdown signal received. Stopping server...")


        except asyncio.CancelledError:
            logger.warning("Server Cancelled")

        except Exception as e:
            logger.error(f"Unexpected error in server run loop: {str(e)}", exc_info=True)

        finally:
            await self.shut_server()
            logger.info("Shutdown complete")

    
    # @logger.error_decorator()
    # async def handle_client(
    #     self,
    #     reader: asyncio.StreamReader,
    #     writer: asyncio.StreamWriter
    # ):
    #     """
        
    #     Function to handle incoming client connections. This is where the core request processing logic is implemented.

        
    #     Args:
    #         reader (asyncio.StreamReader): The stream reader for the client connection.
    #         writer (asyncio.StreamWriter): The stream writer for the client connection.
        
    #     Returns:
    #         None

    #     """

    #     """
    #     FLOW :

    #     Connection accepted
    #             ↓
    #     Read HTTP request
    #             ↓
    #     Parse request
    #             ↓
    #     Route request
    #             ↓
    #     Execute handler
    #             ↓
    #     Build response
    #             ↓
    #     Send response
    #             ↓
    #     Close or keep alive
        
    #     """

    #     try:
    #         logger.info("Accepting client connection from {}".format(writer.get_extra_info('peername')))

    #         raw_data = await reader.read(settings.MAX_REQUEST_SIZE)
    #         request = HTTPParser.parse_request(raw_data)
    #         logger.debug(f"Converted raw request to HTTPRequest object: {request.model_dump()}")
    #         logger.info(f"Received {request.method} request for {request.path}")
            
    #         # Insert Router logic here 
            
    #         body = "<html><body><h1>BigRaga is running</h1><p>Your browser reached handle_client successfully.</p></body></html>"
            
    #         response = (
    #             "HTTP/1.1 200 OK\r\n"
    #             "Content-Type: text/html; charset=utf-8\r\n"
    #             f"Content-Length: {len(body.encode('utf-8'))}\r\n"
    #             "Connection: close\r\n\r\n"
    #             f"{body}"
    #         )

    #         writer.write(response.encode('utf-8'))
    #         await writer.drain()
    #         writer.close()
    #         await writer.wait_closed()


    #     except Exception as e:
    #         raise RuntimeError(f"Error handling client: {str(e)}")

