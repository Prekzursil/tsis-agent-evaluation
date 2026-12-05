"""Shared fixtures for the ``taskgen`` tests."""

import copy

import pytest

from taskgen.cli import DEFAULT_SEED
from taskgen.model import World
from taskgen.world import build_world

_BASE = build_world(DEFAULT_SEED)


@pytest.fixture
def world() -> World:
    """A fresh copy of the starting world; tests may change it freely."""
    return copy.deepcopy(_BASE)
