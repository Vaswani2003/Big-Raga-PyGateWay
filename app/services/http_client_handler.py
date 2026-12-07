import asyncio
import json
from app.core import BigLogger, get_core_settings
from app.services import HTTPParser
from app.services.router import (
    InvalidRouteParameter,
    InvalidQueryParameter,
    MethodNotAllowed,
    RouteNotFound,
    Router,
)

logger = BigLogger(__name__)

_DEFAULT_BODY = (
    "<html><body><h1>BigRaga is running</h1>"
    "<p>Your browser reached handle_client successfully.</p></body></html>"
)


class RagaRequestPipeline:
    """
    HTTP client connection handler for processing incoming client requests.
    Handles parsing, routing, and response building for all client connections.
    """

    def __init__(self, router: Router | None = None):
        self.router = router

    @logger.error_decorator()
    async def handle_client(
            self,
            reader: asyncio.StreamReader,
            writer: asyncio.StreamWriter
    ):
        """
        Handle incoming client connections. This is where the core request processing logic is implemented.

        Args:
            reader (asyncio.StreamReader): The stream reader for the client connection.
            writer (asyncio.StreamWriter): The stream writer for the client connection.

        Returns:
            None
        """
        try:
            SETTINGS = get_core_settings()
            logger.info("Accepting client connection from {}".format(writer.get_extra_info('peername')))

            raw_data = await reader.read(SETTINGS.MAX_REQUEST_SIZE)
            request = HTTPParser.parse_request(raw_data)

            logger.debug(f"Converted raw request to HTTPRequest object: {request.model_dump()}")
            logger.info(f"Received {request.method} request for {request.path}")

            additional_headers = ""
            if self.router is None:
                status, content_type, body = 200, "text/html; charset=utf-8", _DEFAULT_BODY
            else:
                try:
                    result = await self.router.dispatch(
                        request.method,
                        request.path,
                        request.query_params,
                    )
                except RouteNotFound:
                    status, content_type, body = 404, "text/plain; charset=utf-8", "Not Found"
                except MethodNotAllowed as exc:
                    status, content_type, body = (
                        405,
                        "text/plain; charset=utf-8",
                        "Method Not Allowed",
                    )
                    allowed_methods = ", ".join(
                        sorted(method.value for method in exc.allowed_methods)
                    )
                    additional_headers = f"Allow: {allowed_methods}\r\n"
                except (InvalidRouteParameter, InvalidQueryParameter):
                    status, content_type, body = 400, "text/plain; charset=utf-8", "Bad Request"
                else:
                    if isinstance(result, str):
                        status, content_type, body = 200, "text/plain; charset=utf-8", result
                    else:
                        status, content_type = 200, "application/json; charset=utf-8"
                        body = json.dumps(result)

            reason = {
                200: "OK",
                400: "Bad Request",
                404: "Not Found",
                405: "Method Not Allowed",
            }[status]
            body_bytes = body.encode("utf-8")
            response = (
                f"HTTP/1.1 {status} {reason}\r\n"
                f"Content-Type: {content_type}\r\n"
                f"Content-Length: {len(body_bytes)}\r\n"
                f"{additional_headers}"
                "Connection: close\r\n\r\n"
            ).encode("ascii") + body_bytes

            writer.write(response)
            await writer.drain()

        except Exception as e:
            logger.error(f"Error handling client: {str(e)}", exc_info=True)
            raise
        finally:
            writer.close()
            await writer.wait_closed()


# Module-level singleton instance
_handler_instance = RagaRequestPipeline()


def get_request_pipeline() -> RagaRequestPipeline:
    """
    Get the singleton instance of the request pipeline.

    Returns:
        RagaRequestPipeline: The singleton instance of the request pipeline.
    """
    return _handler_instance