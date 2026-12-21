import pytest
from fake_transbank import FakeTransbank


@pytest.fixture
def tbk(monkeypatch):
    fake = FakeTransbank()
    for var in ("TBK_ENV", "TBK_COMMERCE_CODE", "TBK_API_KEY_SECRET", "TBK_MALL_COMMERCE_CODE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("TBK_HOST", fake.host)
    yield fake
    fake.close()


@pytest.fixture
def anyio_backend():
    return "asyncio"
