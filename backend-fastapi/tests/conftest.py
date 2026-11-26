from __future__ import annotations

import logging

import pytest

from tests.fakes import FakeRedis, FakeRequest


@pytest.fixture
def fake_redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def fake_request() -> FakeRequest:
    return FakeRequest()


@pytest.fixture
def logger() -> logging.Logger:
    return logging.getLogger("tests")
