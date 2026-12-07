import inspect
import re
import types
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Pattern, Union, get_args, get_origin, get_type_hints
from urllib.parse import unquote
from app.view_models import HTTPMethod


class RouteNotFound(LookupError):
    pass


class InvalidRouteParameter(ValueError):
    pass


class InvalidQueryParameter(ValueError):
    pass


class MethodNotAllowed(Exception):
    def __init__(self, allowed_methods: set[HTTPMethod]):
        self.allowed_methods = frozenset(allowed_methods)
        super().__init__("Method not allowed for this path")


@dataclass(frozen=True)
class _Route:
    method: HTTPMethod
    template: str
    pattern: Pattern[str]
    parameter_names: tuple[str, ...]
    parameter_types: dict[str, Any]
    query_parameter_names: tuple[str, ...]
    required_query_parameters: tuple[str, ...]
    endpoint: Callable[..., Any]


class Router:
    """Register method-and-path endpoints and dispatch to matching handlers.

    A router combines its prefix with each path template registered through
    :meth:`add_endpoints`. Templates may contain named parameters such as
    ``/customer/{customer_id}``; their values are passed to the endpoint by
    name and converted using supported type annotations. Routers can be
    composed with :meth:`include_router`. Other endpoint parameters are bound
    from query parameters by name.

    Routes are matched using both the HTTP method and path.
    """

    def __init__(self, prefix: str = ""):
        """Create a router that prepends ``prefix`` to registered paths."""
        normalized_prefix = prefix.strip("/")
        self.prefix = f"/{normalized_prefix}" if normalized_prefix else ""
        self._routes: list[_Route] = []

    def include_router(
        self,
        router: "Router | None" = None,
        *,
        get_endpoints: Mapping[str, Callable[..., Any]] | None = None,
        post_endpoints: Mapping[str, Callable[..., Any]] | None = None,
        put_endpoints: Mapping[str, Callable[..., Any]] | None = None,
        delete_endpoints: Mapping[str, Callable[..., Any]] | None = None,
        patch_endpoints: Mapping[str, Callable[..., Any]] | None = None,
        head_endpoints: Mapping[str, Callable[..., Any]] | None = None,
        options_endpoints: Mapping[str, Callable[..., Any]] | None = None,
    ) -> None:
        """Register method-specific endpoint maps or compose another router.

        Raises:
            ValueError: If a method/path pair is duplicated or no router or
                endpoint maps are supplied.
        """
        method_maps = (
            (HTTPMethod.GET, get_endpoints),
            (HTTPMethod.POST, post_endpoints),
            (HTTPMethod.PUT, put_endpoints),
            (HTTPMethod.DELETE, delete_endpoints),
            (HTTPMethod.PATCH, patch_endpoints),
            (HTTPMethod.HEAD, head_endpoints),
            (HTTPMethod.OPTIONS, options_endpoints),
        )
        if router is None and not any(routemap is not None for _, routemap in method_maps):
            raise ValueError("Provide a router or at least one method endpoint map")

        registered_routes = {(route.method, route.template) for route in self._routes}
        new_routes: list[_Route] = []
        if router is not None:
            for route in router._routes:
                key = (route.method, route.template)
                if key in registered_routes:
                    raise ValueError(
                        f"Route already registered: {route.method.value} {route.template}"
                    )
                registered_routes.add(key)
                new_routes.append(route)

        for method, routemap in method_maps:
            if routemap is not None:
                new_routes.extend(
                    self._build_routes(routemap, method, registered_routes)
                )

        self._routes.extend(new_routes)
        self._routes.sort(key=lambda route: len(route.parameter_names))

    def add_endpoints(
        self,
        routemap: Mapping[str, Callable[..., Any]],
        method: HTTPMethod = HTTPMethod.GET,
    ) -> None:
        """Register a path-to-endpoint mapping for one HTTP method.

        Each key is combined with this router's prefix. Named path parameters
        must correspond to the endpoint's required argument names. The method
        defaults to ``GET``; use :meth:`include_router` to register separate
        maps for several methods together.

        Raises:
            TypeError: If a mapped endpoint is not callable.
            ValueError: If a path is invalid or duplicated for that method, or
                a path parameter has no matching endpoint argument.
        """
        registered_routes = {(route.method, route.template) for route in self._routes}
        new_routes = self._build_routes(routemap, method, registered_routes)
        self._routes.extend(new_routes)
        self._routes.sort(key=lambda route: len(route.parameter_names))

    def _build_routes(
        self,
        routemap: Mapping[str, Callable[..., Any]],
        method: HTTPMethod,
        registered_routes: set[tuple[HTTPMethod, str]],
    ) -> list[_Route]:
        new_routes: list[_Route] = []
        for path, endpoint in routemap.items():
            if not isinstance(path, str) or not path:
                raise ValueError("Route paths must be non-empty strings")
            if not callable(endpoint):
                raise TypeError(f"Endpoint for {path!r} must be callable")

            full_path = f"{self.prefix}/{path.lstrip('/')}" if self.prefix else f"/{path.lstrip('/')}"
            if "?" in full_path or "#" in full_path:
                raise ValueError(f"Route paths must not include a query or fragment: {path!r}")
            route_key = (method, full_path)
            if route_key in registered_routes:
                raise ValueError(f"Route already registered: {method.value} {full_path}")

            pattern, parameter_names = self._compile_path(full_path)
            signature = inspect.signature(endpoint)
            type_hints = get_type_hints(endpoint)
            for parameter in signature.parameters.values():
                if parameter.kind is inspect.Parameter.POSITIONAL_ONLY:
                    raise ValueError(
                        f"Endpoint {endpoint.__name__!r} has positional-only "
                        f"parameter {parameter.name!r}; endpoint parameters must "
                        "be passed by name"
                    )

            missing_path_parameters = set(parameter_names).difference(signature.parameters)
            if missing_path_parameters:
                name = sorted(missing_path_parameters)[0]
                raise ValueError(
                    f"Route parameter {name!r} has no matching argument in "
                    f"endpoint {endpoint.__name__!r}"
                )

            keyword_parameters = {
                name: parameter
                for name, parameter in signature.parameters.items()
                if parameter.kind
                in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
            }
            query_parameter_names = tuple(
                name for name in keyword_parameters if name not in parameter_names
            )
            required_query_parameters = tuple(
                name
                for name in query_parameter_names
                if keyword_parameters[name].default is inspect.Parameter.empty
            )

            new_routes.append(
                _Route(
                    method=method,
                    template=full_path,
                    pattern=pattern,
                    parameter_names=parameter_names,
                    parameter_types={
                        name: type_hints.get(name, parameter.annotation)
                        for name, parameter in keyword_parameters.items()
                    },
                    query_parameter_names=query_parameter_names,
                    required_query_parameters=required_query_parameters,
                    endpoint=endpoint,
                )
            )
            registered_routes.add(route_key)
        return new_routes

    async def dispatch(
        self,
        method: HTTPMethod,
        path: str,
        query_params: Mapping[str, list[str]] | None = None,
    ) -> Any:
        """Call the endpoint matching ``method`` and ``path``.

        Async endpoints are awaited; synchronous endpoints are called directly.
        Path and query parameters are passed by name and converted using type
        annotations. Query parameters not declared by the endpoint are ignored.

        Raises:
            InvalidRouteParameter: If a captured value cannot be converted.
            InvalidQueryParameter: If a query argument is missing, repeated for
                a scalar parameter, or cannot be converted.
            RouteNotFound: If no registered route matches the path.
            MethodNotAllowed: If the path exists for other methods.
        """
        query_params = query_params or {}
        allowed_methods: set[HTTPMethod] = set()
        for route in self._routes:
            match = route.pattern.fullmatch(path)
            if match is None:
                continue
            if route.method != method:
                allowed_methods.add(route.method)
                continue

            parameters: dict[str, Any] = {}
            for name in route.parameter_names:
                value = unquote(match.group(name))
                annotation = route.parameter_types[name]
                converter = self._converter_for(annotation)
                try:
                    parameters[name] = converter(value) if converter else value
                except (TypeError, ValueError) as exc:
                    raise InvalidRouteParameter(
                        f"Invalid value for route parameter {name!r}"
                    ) from exc

            for name in route.query_parameter_names:
                values = query_params.get(name)
                if values is None:
                    if name in route.required_query_parameters:
                        raise InvalidQueryParameter(
                            f"Missing required query parameter {name!r}"
                        )
                    continue
                try:
                    parameters[name] = self._convert_query_values(
                        values,
                        route.parameter_types[name],
                    )
                except (TypeError, ValueError) as exc:
                    raise InvalidQueryParameter(
                        f"Invalid value for query parameter {name!r}"
                    ) from exc

            result = route.endpoint(**parameters)
            if inspect.isawaitable(result):
                result = await result
            return result

        if allowed_methods:
            raise MethodNotAllowed(allowed_methods)
        raise RouteNotFound(f"No route registered for {path!r}")

    @staticmethod
    def _compile_path(path: str) -> tuple[Pattern[str], tuple[str, ...]]:
        """Compile a path template into a regex and its parameter names."""
        parts: list[str] = []
        parameter_names: list[str] = []
        cursor = 0

        for match in re.finditer(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", path):
            literal = path[cursor:match.start()]
            if "{" in literal or "}" in literal:
                raise ValueError(f"Malformed route parameter in {path!r}")

            name = match.group(1)
            if name in parameter_names:
                raise ValueError(f"Duplicate route parameter {name!r} in {path!r}")

            parts.append(re.escape(literal))
            parts.append(f"(?P<{name}>[^/]+)")
            parameter_names.append(name)
            cursor = match.end()

        trailing = path[cursor:]
        if "{" in trailing or "}" in trailing:
            raise ValueError(f"Malformed route parameter in {path!r}")
        parts.append(re.escape(trailing))
        return re.compile("".join(parts)), tuple(parameter_names)

    @staticmethod
    def _converter_for(annotation: Any) -> Callable[[str], Any] | None:
        """Return a converter for supported path parameter annotations."""
        annotation = Router._unwrap_optional(annotation)
        if annotation in (int, float, str):
            return annotation
        if annotation is bool:
            def to_bool(value: str) -> bool:
                normalized = value.lower()
                if normalized in ("true", "1"):
                    return True
                if normalized in ("false", "0"):
                    return False
                raise ValueError("Expected true, false, 1, or 0")

            return to_bool
        return None

    @classmethod
    def _convert_query_values(cls, values: list[str], annotation: Any) -> Any:
        annotation = cls._unwrap_optional(annotation)
        if get_origin(annotation) is list:
            item_types = get_args(annotation)
            item_type = item_types[0] if item_types else str
            return [cls._convert_query_scalar(value, item_type) for value in values]

        if len(values) != 1:
            raise ValueError("Repeated values require a list-typed query parameter")
        return cls._convert_query_scalar(values[0], annotation)

    @classmethod
    def _convert_query_scalar(cls, value: str, annotation: Any) -> Any:
        if annotation in (inspect.Parameter.empty, Any):
            return value

        annotation = cls._unwrap_optional(annotation)
        converter = cls._converter_for(annotation)
        if converter is None:
            raise ValueError(f"Unsupported query parameter type: {annotation}")
        return converter(value)

    @staticmethod
    def _unwrap_optional(annotation: Any) -> Any:
        origin = get_origin(annotation)
        if origin in (Union, types.UnionType):
            arguments = get_args(annotation)
            non_none_arguments = tuple(
                argument for argument in arguments if argument is not type(None)
            )
            if len(arguments) == 2 and len(non_none_arguments) == 1:
                return non_none_arguments[0]
        return annotation

