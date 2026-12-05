"""Harness toolkits of the ecommerce4 domain, built from ``taskgen.registry``.

Nothing is implemented here. Each tool, setup helper and check helper of the
``taskgen`` package becomes a toolkit method with the same name, signature and
docstring (minus the leading ``world`` argument), so the tool descriptions the
agent and the simulated customer see are the ones in ``taskgen/desk.py`` and
``taskgen/shopper.py``.

Both toolkits reach both databases. A customer-side write (paying a balance,
scanning a receipt) changes the store's records, and every store-side write
refreshes what the app shows, inside the same call. The harness's gold replay
calls tools without syncing in between, so state must never depend on a sync.
"""

import inspect
from typing import Any, Callable

from tau2.environment.toolkit import ToolKitBase, ToolKitType, ToolType, is_tool

from .data_model import ShopperAppDB, StoreDB

from taskgen import registry  # isort: skip  (importable once data_model set sys.path)


class _Side(ToolKitBase):
    """One side's toolkit; ``peer`` is the other side's."""

    peer: "_Side"
    owns_store: bool

    def run(self, func: Callable[..., Any], arguments: dict[str, Any]) -> Any:
        """Call a ``taskgen`` function on the world made of both databases."""
        store_db = self.db if self.owns_store else self.peer.db
        app_db = self.peer.db if self.owns_store else self.db
        world = {
            "store": {name: getattr(store_db, name) for name in StoreDB.model_fields},
            "app": {name: getattr(app_db, name) for name in ShopperAppDB.model_fields},
        }
        try:
            return func(world, **arguments)
        finally:  # top-level values (the logged-in customer) are replaced, not mutated
            for name, value in world["store"].items():
                setattr(store_db, name, value)
            for name, value in world["app"].items():
                setattr(app_db, name, value)


def _method(name: str, func: Callable[..., Any]) -> Callable[..., Any]:
    """Wrap a ``taskgen`` function as a toolkit method with its own signature."""
    signature = inspect.signature(func)
    own = inspect.Parameter("self", inspect.Parameter.POSITIONAL_OR_KEYWORD)

    def method(self: _Side, **arguments: Any) -> Any:
        return self.run(func, arguments)

    method.__name__ = method.__qualname__ = name
    method.__doc__ = func.__doc__
    method.__signature__ = signature.replace(  # type: ignore[attr-defined]
        parameters=[own, *list(signature.parameters.values())[1:]]
    )
    return method


def _toolkit(
    class_name: str,
    doc: str,
    owns_store: bool,
    tools: dict[str, registry.ToolSpec],
    helpers: dict[str, Callable[..., Any]],
) -> type[_Side]:
    members: dict[str, Any] = {"__doc__": doc, "__module__": __name__, "owns_store": owns_store}
    for name, spec in tools.items():
        kind = ToolType.WRITE if spec.writes else ToolType.READ
        members[name] = is_tool(kind)(_method(name, spec.func))
    for name, func in helpers.items():
        members[name] = _method(name, func)
    return ToolKitType(class_name, (_Side,), members)


StoreTools = _toolkit(
    "StoreTools",
    "The support agent's tools (taskgen.desk).",
    True,
    registry.AGENT_TOOLS,
    registry.AGENT_HELPERS,
)
ShopperTools = _toolkit(
    "ShopperTools",
    "The customer's shopping-app tools (taskgen.shopper).",
    False,
    registry.USER_TOOLS,
    registry.USER_HELPERS,
)
