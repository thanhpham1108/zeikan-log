from pathlib import Path

import pytest
from decision_engine.codec import read
from decision_engine.engine import Engine, Snapshot

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT.parent / "Decision_Engine"


@pytest.fixture(scope="session")
def snap():
    return Snapshot()


@pytest.fixture(scope="session")
def eng(snap):
    return Engine(snap, cache_size=0)


@pytest.fixture
def demo():
    return read(ENGINE / "examples/import_case.json")


@pytest.fixture
def tax():
    return read(ENGINE / "examples/tax_case.json")


@pytest.fixture
def ship():
    return read(ENGINE / "examples/shipment.json")
