from __future__ import annotations

import pymongo
import pymongo_inmemory
import pytest
from pymongo_inmemory.context import Context

from karma_flow.db import ensure_indexes


@pytest.fixture(scope="session")
def mongod():
    mongo = pymongo_inmemory.Mongod(Context())
    mongo.start()
    yield mongo
    mongo.stop()


@pytest.fixture()
def db(mongod):
    client = pymongo.MongoClient(mongod.connection_string)
    test_db = client["karma_flow_test"]
    ensure_indexes(test_db)
    yield test_db
    client.drop_database("karma_flow_test")
