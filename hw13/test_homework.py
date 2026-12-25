import asyncio
import homework


def test_download(monkeypatch):
    def fake_fetch(url):
        if url == "bad":
            raise ConnectionError("ошибка")
        return 123

    monkeypatch.setattr(homework, "fetch", fake_fetch)
    result = homework.download_all(["good", "bad", "other"], 2)
    assert result["good"] == 123
    assert result["bad"] == "error: ошибка"
    assert set(result) == {"good", "bad", "other"}


def test_primes():
    assert homework.count_primes(0, 100) == 25
    assert homework.count_primes(0, 1_000_000) == 78498
    expected = homework.count_primes(0, 1000)
    assert homework.count_parallel(1000, 4, 2) == expected
    assert homework.count_parallel(1000, 4, 2, True) == expected


def test_async_limit(monkeypatch):
    active = 0
    maximum = 0

    async def fake_api(i):
        nonlocal active, maximum
        active += 1
        maximum = max(maximum, active)
        try:
            await asyncio.sleep(0.01)
            return {"id": i}
        finally:
            active -= 1

    monkeypatch.setattr(homework, "fake_api", fake_api)

    async def run():
        sem = asyncio.Semaphore(5)
        return await asyncio.gather(*(homework.fetch_with_retry(i, sem) for i in range(20)))

    results = asyncio.run(run())
    assert maximum <= 5
    assert maximum == 5
    assert all(result is not None for result, retries in results)


def test_retry(monkeypatch):
    calls = 0

    async def fake_api(i):
        nonlocal calls
        calls += 1
        if calls < 3:
            raise ConnectionError("ошибка")
        return {"id": i}

    monkeypatch.setattr(homework, "fake_api", fake_api)
    result, retries = asyncio.run(homework.fetch_with_retry(7))
    assert result == {"id": 7}
    assert retries == 2
    assert calls == 3
