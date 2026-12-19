from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from zeikan.config import database_url


@lru_cache
def engine():
    return create_engine(
        database_url(),
        pool_size=3,
        max_overflow=2,
        pool_pre_ping=True,
        hide_parameters=True,
        pool_timeout=12,
        connect_args={"connect_timeout": 12, "prepare_threshold": None},
    )


def session():
    return Session(engine(), expire_on_commit=False)


def get_db():
    with session() as db:
        yield db
