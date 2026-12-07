import asyncio
from app import RagaServer
from app.services import Router


GET_CUSTOMER_BY_ID = "/customer/{customer_id}"
GET_CUSTOMERS = "/customer"


async def get_customers_by_id(customer_id: int) -> dict[str, int]:
    return {"customer_id": customer_id}


async def get_customers(limit: int = 100) -> list[dict[str, int]]:
    customers = [{"customer_id": 1}, {"customer_id": 2}]
    return customers[:limit]


async def create_customer() -> dict[str, str]:
    return {"status": "created"}


get_endpoints = {
    GET_CUSTOMER_BY_ID: get_customers_by_id,
    GET_CUSTOMERS: get_customers,
}
post_endpoints = {
    GET_CUSTOMERS: create_customer,
}

customer_router = Router(prefix="/api/v1/")
customer_router.include_router(
    get_endpoints=get_endpoints,
    post_endpoints=post_endpoints,
)


async def main():
    app = RagaServer(
        host="0.0.0.0",
        port=8000,
    )
    app.include_router(customer_router)
    await app.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
