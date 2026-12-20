import pytest
from common import load, OUT


@pytest.fixture(scope="session")
def lines():
    return load(OUT / "hs_codes.parquet")


@pytest.fixture(scope="session")
def tree():
    return load(OUT / "hierarchy.parquet")
