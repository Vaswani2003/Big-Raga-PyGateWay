import unittest

from app.services.router import (
    InvalidQueryParameter,
    MethodNotAllowed,
    RouteNotFound,
    Router,
)
from app.view_models import HTTPMethod


async def get_customer(customer_id: int) -> dict[str, int]:
    return {"customer_id": customer_id}


async def get_customers() -> list[str]:
    return ["customer"]


async def create_customer() -> str:
    return "created"


async def search_customers(
    limit: int,
    tags: list[str] | None = None,
) -> dict[str, int | list[str] | None]:
    return {"limit": limit, "tags": tags}


class RouterMethodTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.router = Router(prefix="/api/v1")
        self.router.include_router(
            get_endpoints={
                "/customer/{customer_id}": get_customer,
                "/customer": get_customers,
                "/search": search_customers,
            },
            post_endpoints={"/customer": create_customer},
        )

    async def test_dispatches_matching_method_and_path(self) -> None:
        self.assertEqual(
            await self.router.dispatch(HTTPMethod.GET, "/api/v1/customer/42"),
            {"customer_id": 42},
        )
        self.assertEqual(
            await self.router.dispatch(HTTPMethod.GET, "/api/v1/customer"),
            ["customer"],
        )
        self.assertEqual(
            await self.router.dispatch(HTTPMethod.POST, "/api/v1/customer"),
            "created",
        )

    async def test_binds_and_converts_query_parameters(self) -> None:
        result = await self.router.dispatch(
            HTTPMethod.GET,
            "/api/v1/search",
            {
                "limit": ["5"],
                "tags": ["new", "sale"],
                "unrecognized": ["ignored"],
            },
        )

        self.assertEqual(result, {"limit": 5, "tags": ["new", "sale"]})

    async def test_rejects_missing_and_repeated_scalar_query_parameters(self) -> None:
        with self.assertRaises(InvalidQueryParameter):
            await self.router.dispatch(HTTPMethod.GET, "/api/v1/search")

        with self.assertRaises(InvalidQueryParameter):
            await self.router.dispatch(
                HTTPMethod.GET,
                "/api/v1/search",
                {"limit": ["5", "10"]},
            )

    async def test_raises_method_not_allowed_for_registered_path(self) -> None:
        with self.assertRaises(MethodNotAllowed) as context:
            await self.router.dispatch(HTTPMethod.PUT, "/api/v1/customer")

        self.assertEqual(
            context.exception.allowed_methods,
            frozenset({HTTPMethod.GET, HTTPMethod.POST}),
        )

    async def test_raises_not_found_for_unregistered_path(self) -> None:
        with self.assertRaises(RouteNotFound):
            await self.router.dispatch(HTTPMethod.GET, "/api/v1/missing")


if __name__ == "__main__":
    unittest.main()
