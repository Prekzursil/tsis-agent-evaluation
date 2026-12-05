"""Guards for what the tau2 harness needs from the ``taskgen`` package.

The repository gate runs Python 3.15, but the harness that imports ``taskgen``
(through ``tau2-bench/poc/ecommerce4``) runs Python 3.12. These tests keep the
package inside what 3.12 accepts, and deterministic: no clock, no random
numbers.
"""

import ast
import builtins
from pathlib import Path

import pytest

import taskgen

PACKAGE = Path(taskgen.__file__).resolve().parent
MODULES = sorted(PACKAGE.glob("*.py"))
HARNESS_PYTHON = (3, 12)


def tree_of(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def test_the_package_has_the_expected_modules() -> None:
    assert [path.name for path in MODULES] == [
        "__init__.py",
        "__main__.py",
        "cli.py",
        "desk.py",
        "generator.py",
        "issues.py",
        "model.py",
        "policy.py",
        "registry.py",
        "rules.py",
        "shopper.py",
        "world.py",
    ]


@pytest.mark.parametrize("path", MODULES, ids=lambda path: path.name)
def test_the_source_parses_with_the_harness_grammar(path: Path) -> None:
    ast.parse(path.read_text(encoding="utf-8"), filename=str(path), feature_version=HARNESS_PYTHON)


def test_the_grammar_guard_tells_python_versions_apart() -> None:
    newer = "try:\n    pass\nexcept ValueError, TypeError:\n    pass\n"  # Python 3.14 syntax
    with pytest.raises(SyntaxError):
        ast.parse(newer, feature_version=HARNESS_PYTHON)
    alias = "type Pair = tuple[int, int]\n"  # Python 3.12 syntax
    ast.parse(alias, feature_version=HARNESS_PYTHON)
    with pytest.raises(SyntaxError):
        ast.parse(alias, feature_version=(3, 11))


@pytest.mark.parametrize("path", MODULES, ids=lambda path: path.name)
def test_no_module_reads_the_clock_or_random_numbers(path: Path) -> None:
    """Today's date comes from the database and every pick from SHA-256 over the seed."""
    tree = tree_of(path)
    imported: set[str] = set()
    attributes: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
            assert node.module != "__future__", "annotations must be real objects on Python 3.12"
        elif isinstance(node, ast.Attribute):
            attributes.add(node.attr)
    assert not imported & {"random", "secrets", "time", "uuid", "os"}
    assert not attributes & {"today", "now", "utcnow", "time", "getenv", "environ"}


def annotation_names(node: ast.AST | None) -> set[str]:
    return {name.id for name in ast.walk(node) if isinstance(name, ast.Name)} if node else set()


@pytest.mark.parametrize("path", MODULES, ids=lambda path: path.name)
def test_annotations_only_use_names_defined_above_them(path: Path) -> None:
    """Python 3.12 evaluates annotations when a function or class is defined.

    Python 3.14 and later evaluate them lazily, so a forward reference passes
    this repository's gate and still breaks the import inside the harness.
    """
    defined = set(dir(builtins))
    for node in tree_of(path).body:
        used: set[str] = set()
        if isinstance(node, ast.FunctionDef):
            arguments = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
            for argument in arguments:
                used |= annotation_names(argument.annotation)
            used |= annotation_names(node.returns)
            used -= {getattr(parameter, "name", "") for parameter in node.type_params}
        elif isinstance(node, ast.ClassDef):
            for statement in node.body:
                if isinstance(statement, ast.AnnAssign):
                    used |= annotation_names(statement.annotation)
        elif isinstance(node, ast.AnnAssign):
            used |= annotation_names(node.annotation)
        assert used <= defined, f"{path.name}:{node.lineno} uses {sorted(used - defined)} too early"
        if isinstance(node, ast.Import | ast.ImportFrom):
            defined |= {(alias.asname or alias.name).split(".")[0] for alias in node.names}
        elif isinstance(node, ast.FunctionDef | ast.ClassDef):
            defined.add(node.name)
        elif isinstance(node, ast.Assign | ast.AnnAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            defined |= {target.id for target in targets if isinstance(target, ast.Name)}


def test_the_forward_reference_guard_would_catch_one() -> None:
    source = "def early(value: Later) -> int:\n    return 1\n\n\nclass Later:\n    size: int\n"
    first = ast.parse(source).body[0]
    assert isinstance(first, ast.FunctionDef)
    assert annotation_names(first.args.args[0].annotation) == {"Later"}
    assert "Later" not in dir(builtins)
