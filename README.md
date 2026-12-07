# Big-Raga-PyGateWay

Big Raga is a Python-native API Gateway built from scratch.

It aims to evolve into a lightweight, extensible gateway framework that provides request routing, middleware support, lifecycle management, logging, and transport abstraction without relying on heavy external frameworks.

The project focuses on building core infrastructure components from first principles to deeply understand how backend systems and gateway architectures work.

Big Raga is not designed to compete with mature production gateways. Instead, it is an architectural exploration into how such systems are structured, orchestrated, and scaled.

---

## Philosophy

- Composition over inheritance
- Explicit lifecycle control
- Clear separation of concerns
- Configuration-driven behavior
- Minimal magic, maximum clarity

The goal is to keep the internal design understandable, modular, and evolvable.

---

## Adding Routes

Routes map path templates to endpoint functions. Put the endpoints for a route
group in one dictionary, add it to a router, then include that router on the
server:

```python
from app import RagaServer
from app.services import Router


async def get_customer(customer_id: int) -> dict[str, int]:
    return {"customer_id": customer_id}


async def get_customers(limit: int = 100) -> list[dict[str, int]]:
    customers = [{"customer_id": 1}, {"customer_id": 2}]
    return customers[:limit]


async def create_customer() -> dict[str, str]:
    return {"status": "created"}


customer_router = Router(prefix="/api/v1")
customer_router.include_router(
    get_endpoints={
        "/customer/{customer_id}": get_customer,
        "/customer": get_customers,
    },
    post_endpoints={
        "/customer": create_customer,
    },
)

app = RagaServer()
app.include_router(customer_router)
```

Create separate routers with their own prefixes and endpoint dictionaries to
organize other route groups, and call `app.include_router(...)` for each one.
Endpoint functions may return a string (sent as plain text) or a JSON-compatible
value. Path parameters are passed by name and converted using their type
annotations. A path can have separate handlers for different HTTP methods;
requesting a known path with an unregistered method returns `405 Method Not
Allowed` with an `Allow` header.

Query parameters bind to endpoint arguments by name. Their annotations convert
values such as `limit=5` to an integer; parameters with defaults are optional,
while missing required parameters return `400`. Repeated values such as
`?tag=a&tag=b` bind to a `list[str]`; repeating a scalar parameter returns
`400`. Query keys that are not declared by the endpoint are ignored. For
example, `GET /api/v1/customer?limit=1` calls `get_customers(limit=1)`.

---

## Planned Direction

- Transport abstraction (HTTP / TCP / custom protocols)
- Middleware pipeline
- Request routing engine
- Lifecycle hooks
- Structured logging
- Configuration-driven architecture
- Extensible plugin-style design
- Graceful shutdown and signal handling
- Observability primitives (metrics & tracing)

---

## Long-Term Vision

Big Raga aims to become a minimal yet expressive foundation for experimenting with gateway patterns such as:

- Reverse proxy behavior
- Load balancing strategies
- Request transformation
- Rate limiting
- Authentication and authorization layers

The focus is not feature density, but architectural clarity.

---

This project is an ongoing exploration into backend infrastructure design.
