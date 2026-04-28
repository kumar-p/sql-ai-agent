import pytest
from db import close_pool


@pytest.fixture(autouse=True)
async def reset_db_pool():
    """Close and reset the asyncpg pool before each test so it's recreated in the current event loop."""
    await close_pool()
    yield
    await close_pool()
