import asyncio
import math
import os
import random
import time
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from functools import lru_cache


# Задание 1
def fetch(url):
    time.sleep(random.uniform(0.1, 0.5))
    if random.random() < 0.1:
        raise ConnectionError(f"не удалось загрузить {url}")
    return len(url) * 100


def download_all(urls, max_workers):
    results = {}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(fetch, url): url for url in urls}
        for future in as_completed(futures):
            url = futures[future]
            try:
                results[url] = future.result()
            except Exception as e:
                results[url] = f"error: {e}"
    return results


# Задание 2. Решето для простых чисел
@lru_cache(maxsize=32)
def base_primes(limit):
    sieve = bytearray(b"\x01") * (limit + 1)
    sieve[0:2] = b"\x00\x00"
    for p in range(2, math.isqrt(limit) + 1):
        if sieve[p]:
            sieve[p * p:limit + 1:p] = b"\x00" * ((limit - p * p) // p + 1)
    return [p for p in range(2, limit + 1) if sieve[p]]


def count_primes(start, end):
    # Правая граница не включается
    start = max(start, 2)
    if end <= start:
        return 0
    sieve = bytearray(b"\x01") * (end - start)
    for p in base_primes(math.isqrt(end - 1)):
        first = max(p * p, ((start + p - 1) // p) * p)
        if first < end:
            sieve[first - start:end - start:p] = b"\x00" * ((end - 1 - first) // p + 1)
    return sum(sieve)


def make_chunks(n, pieces):
    return [(n * i // pieces, n * (i + 1) // pieces) for i in range(pieces)]


def count_parallel(n, pieces, workers, processes=False):
    chunks = make_chunks(n, pieces)
    executor = ProcessPoolExecutor if processes else ThreadPoolExecutor
    with executor(max_workers=workers) as pool:
        futures = [pool.submit(count_primes, start, end) for start, end in chunks]
        return sum(future.result() for future in futures)


# Задание 3
async def fake_api(request_id):
    delay = random.uniform(0.1, 2.0)
    await asyncio.sleep(delay)
    if random.random() < 0.1:
        raise ConnectionError(f"запрос {request_id}: сервер вернул 500")
    return {"id": request_id, "delay": round(delay, 2)}


_loop = None
_semaphore = None

async def fetch_with_retry(request_id, semaphore=None):
    global _loop, _semaphore
    if semaphore is None:
        loop = asyncio.get_running_loop()
        if _loop is not loop:
            _loop = loop
            _semaphore = asyncio.Semaphore(5)
        semaphore = _semaphore
    retries = 0
    for attempt in range(4):
        try:
            async with semaphore:
                result = await asyncio.wait_for(fake_api(request_id), timeout=1)
            return result, retries
        except (ConnectionError, asyncio.TimeoutError):
            if attempt == 3:
                return None, retries
            retries += 1
            await asyncio.sleep(0.1 * 2 ** attempt)


async def main():
    start = time.perf_counter()
    semaphore = asyncio.Semaphore(5)
    results = await asyncio.gather(*(fetch_with_retry(i, semaphore) for i in range(50)))
    success = sum(result is not None for result, retries in results)
    retries = sum(retries for result, retries in results)
    print("Успешных:", success)
    print("Ошибок окончательно:", len(results) - success)
    print("Повторов:", retries)
    print(f"Время: {time.perf_counter() - start:.2f} сек")


def measure(label, function, *args):
    start = time.perf_counter()
    result = function(*args)
    seconds = time.perf_counter() - start
    print(f"{label}: {seconds:.3f} сек", flush=True)
    return result, seconds


def benchmark():
    urls = [f"https://example.com/page/{i}" for i in range(50)]
    for workers in [1, 5, 20, 50]:
        measure(f"download workers={workers}", download_all, urls, workers)

    n = 5_000_000
    result, _ = measure("sequential", count_primes, 0, n)
    print("Простых:", result, flush=True)
    assert result == 348513
    for workers in [2, 4, os.cpu_count() or 1]:
        result, _ = measure(f"threads workers={workers}, chunks={workers}", count_parallel,
                            n, workers, workers, False)
        assert result == 348513
        result, _ = measure(f"processes workers={workers}, chunks={workers}", count_parallel,
                            n, workers, workers, True)
        assert result == 348513
    for pieces in [4, 100, 10000]:
        result, _ = measure(f"processes workers=4, chunks={pieces}", count_parallel,
                            n, pieces, 4, True)
        assert result == 348513


if __name__ == "__main__":
    import sys
    if "--bench" in sys.argv:
        benchmark()
    else:
        asyncio.run(main())
