"""No network fixtures. The integration subset reads the owner's local research export."""

import pytest
from regbase import BASE, OUT, WORK, read
from mapping.hs import Inventory, PHASE2A
from retrieval.query import Research
from change_detection.ledger import Ledger


@pytest.fixture(scope="session")
def inv():
    return Inventory(PHASE2A)


@pytest.fixture(scope="session")
def manifest():
    if not (OUT / "manifest.json").exists():
        pytest.skip("Export not available. Run export before the snapshot suite.")
    return read(OUT / "manifest.json")


@pytest.fixture(scope="session")
def db(manifest):
    with Research(OUT, WORK, as_known_at=manifest["generated_at"]) as q:
        yield q


@pytest.fixture
def ledger(tmp_path):
    with Ledger(tmp_path) as l:
        yield l
