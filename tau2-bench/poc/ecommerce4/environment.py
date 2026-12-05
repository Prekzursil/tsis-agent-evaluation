"""Environment and task loading for the ecommerce4 domain (tau2-bench v2.0.0 @ cc1df47).

Follows the domain contract in the harness's ``src/tau2/domains/README.md``
(``get_environment`` / ``get_tasks`` / ``get_task_split``) but lives outside
the harness clone; ``poc/load_ecommerce4.py`` registers it at runtime.
"""

from pathlib import Path
from typing import Optional

from tau2.data_model.tasks import Task
from tau2.environment.environment import Environment
from tau2.utils import load_file

from .data_model import (
    DB_PATH,
    DOMAIN_NAME,
    POLICY_PATH,
    TASK_SET_PATH,
    USER_DB_PATH,
    ShopperAppDB,
    StoreDB,
)
from .tools import ShopperTools, StoreTools

from taskgen import rules  # isort: skip  (importable once data_model set sys.path)


class StoreEnvironment(Environment):
    """The dual-control store: an agent toolkit and a customer toolkit over two databases."""

    def sync_tools(self) -> None:
        """Rebuild the app's view of the store.

        Every tool already does this when it writes; repeating it here keeps
        the view right when a database is replaced wholesale (task
        ``initialization_data``). It is idempotent, so the harness's gold
        replay, which never syncs, still ends in the same state.
        """
        self.tools.run(rules.refresh_mirror, {})


def get_environment(
    db: Optional[StoreDB] = None,
    user_db: Optional[ShopperAppDB] = None,
    solo_mode: bool = False,
) -> Environment:
    db = StoreDB.load(str(DB_PATH)) if db is None else db.model_copy(deep=True)
    user_db = ShopperAppDB.load(str(USER_DB_PATH)) if user_db is None else user_db.model_copy(deep=True)
    tools = StoreTools(db)
    user_tools = ShopperTools(user_db)
    tools.peer, user_tools.peer = user_tools, tools
    with open(POLICY_PATH, "r", encoding="utf-8") as fp:
        policy = fp.read()
    env = StoreEnvironment(
        domain_name=DOMAIN_NAME,
        policy=policy,
        tools=tools,
        user_tools=user_tools,
    )
    if solo_mode:
        env.set_solo_mode(True)
    return env


def get_tasks(task_split_name: Optional[str] = None) -> list[Task]:
    tasks = [Task.model_validate(task) for task in load_file(str(TASK_SET_PATH))]
    if task_split_name is None:
        return tasks
    task_splits = get_task_split()
    if task_split_name not in task_splits:
        raise ValueError(
            f"Invalid task split name: {task_split_name}. Valid splits are: {list(task_splits)}"
        )
    wanted = set(task_splits[task_split_name])
    return [task for task in tasks if task.id in wanted]


def get_task_split() -> dict[str, list[str]]:
    split_file = Path(TASK_SET_PATH).parent / f"split_{Path(TASK_SET_PATH).stem}.json"
    return load_file(str(split_file))
