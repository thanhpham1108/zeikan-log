"""The application and Alembic must resolve to the same safe PostgreSQL target."""

import pytest
from sqlalchemy.dialects.postgresql.psycopg import PGDialect_psycopg
from zeikan import config


@pytest.fixture
def urls(monkeypatch):
    for key in ("PGHOST", "PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE", "PGPORT"):
        monkeypatch.delenv(key, raising=False)
    fake = {
        "NEON_BRANCH": "zeikan-dev",
        "NEON_BRANCH_ID": "br-test",
        "ZEIKAN_DEV_BRANCH_ID": "br-test",
        "ZEIKAN_DEV_ENDPOINT": "ep-test",
        "ZEIKAN_DEV_HOST": "ep-test.example.neon.tech",
    }
    monkeypatch.setattr(config, "settings", lambda: fake)

    def use(value):
        fake.update(DATABASE_URL=value, DATABASE_URL_UNPOOLED=value)

    return use


@pytest.mark.parametrize("direct", (False, True))
def test_host_overrides_blocked(direct, urls, monkeypatch):
    for authority in ("", "localhost", "ep-test.example.neon.tech"):
        for suffix in (
            "host=other.invalid",
            "hostaddr=192.0.2.1",
            "service=other",
            "host=/tmp,other",
            "host=remote&host=/tmp",
            "host=/tmp:999",
            "port=999",
            "options=other",
        ):
            urls(f"postgresql://{authority}/db?{suffix}")
            with pytest.raises(RuntimeError):
                config.database_url(direct=direct)
    for host in (
        "",
        "ep-wrong.example.neon.tech",
        "unknown.invalid",
        "localhost,remote.invalid",
        "ep-test.example.neon.tech,ep-other.example.neon.tech",
        "ep-test.other.neon.tech",
        "ep-test..neon.tech",
        "ep-test-pooler.example.neon.tech,ep-other.example.neon.tech",
    ):
        urls("postgresql://" + host + "/db")
        with pytest.raises(RuntimeError):
            config.database_url(direct=direct)
    urls("postgresql://localhost/db")
    for key in ("PGHOST", "PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE", "PGPORT"):
        monkeypatch.setenv(key, "other.invalid")
        with pytest.raises(RuntimeError):
            config.database_url(direct=direct)
        monkeypatch.delenv(key)


@pytest.mark.parametrize("direct", (False, True))
def test_safe_driver_target(direct, urls, tmp_path):
    urls(f"postgresql:///db?host={tmp_path}")
    driver = PGDialect_psycopg()
    assert driver.create_connect_args(config.database_url(direct=direct))[1]["host"] == str(
        tmp_path
    )
    urls("postgresql://ep-test.example.neon.tech/db?sslmode=require&channel_binding=require")
    args = driver.create_connect_args(config.database_url(direct=direct))[1]
    assert args["host"] == "ep-test.example.neon.tech"
    assert args["sslmode"] == "verify-full" and args["channel_binding"] == "require"
    urls("postgresql://ep-test-pooler.example.neon.tech/db")
    if direct:
        with pytest.raises(RuntimeError):
            config.database_url(direct=True)
    else:
        assert (
            driver.create_connect_args(config.database_url())[1]["host"]
            == "ep-test-pooler.example.neon.tech"
        )
