"""Harness-side databases of the ecommerce4 domain.

Two databases, as the tau2 dual-control contract asks for: ``StoreDB`` behind
the agent's tools and ``ShopperAppDB`` behind the customer's tools. Their
fields are the plain-data shapes defined in ``taskgen.model``, so the harness
and the generator read and write the very same structures.
"""

import sys
from pathlib import Path
from typing import Optional

from tau2.environment.db import DB

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:  # the repository is a multi-top-level tree, not a package
    sys.path.insert(0, str(REPO_ROOT))

from taskgen.model import DOMAIN, Account, Coupon, Customer, Order, VatSettings  # noqa: E402

DATA_DIR = Path(__file__).parent / "data"
DB_PATH = DATA_DIR / "db.json"
USER_DB_PATH = DATA_DIR / "user_db.json"
POLICY_PATH = DATA_DIR / "policy.md"
TASK_SET_PATH = DATA_DIR / "tasks.json"
DOMAIN_NAME = DOMAIN


class StoreDB(DB):
    """The store's back office: what the support agent's tools work on."""

    today: str
    vat: VatSettings
    customers: dict[str, Customer]
    coupons: dict[str, Coupon]
    orders: dict[str, Order]


class ShopperAppDB(DB):
    """The customers' shopping app: what the customer's tools work on."""

    active_customer: Optional[str]
    accounts: dict[str, Account]
