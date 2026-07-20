import time
import asyncio


# 동기 처리
def fetch_sync(item_id):
    time.sleep(0.1)  # 네트워크 대기를 흉내
    return {"id": item_id, "ok": True}


start = time.perf_counter()
results = [fetch_sync(i) for i in range(60)]
print(f"동기: {time.perf_counter() - start:.2f}초")


# 기본 비동기 처리
# async / await 로 바꿔본다 (문법 익히기)
async def fetch(item_id):
    await asyncio.sleep(0.1)
    return {"id": item_id, "ok": True}


async def run_single_fetch():
    result = await fetch(1)
    return result


asyncio.run(run_single_fetch())


# gather를 사용하여 60개를 '동시에' 던지기
async def run_gather():
    tasks = [fetch(i) for i in range(60)]
    results = await asyncio.gather(*tasks)
    return results


start = time.perf_counter()

asyncio.run(run_gather())

print(f"비동기: {time.perf_counter() - start:.2f}초")


# 백프레셔 — Semaphore 로 동시 요청 수 제한
MAX_CONCURRENT = 10


async def fetch_limited(item_id, sem):
    async with sem:
        await asyncio.sleep(0.1)
        return {"id": item_id, "ok": True}  # with 블록을 나가면 입장권 자동 반남


async def rum_semaphore():
    sem = asyncio.Semaphore(MAX_CONCURRENT)
    tasks = [fetch_limited(i, sem) for i in range(60)]
    results = await asyncio.gather(*tasks)
    return results


start = time.perf_counter()
limited_results = asyncio.run(rum_semaphore())
print(f"Semaphore 적용: {time.perf_counter() - start:.2f}초")
print(f"처리결과: {len(limited_results)}건")


# Python 3.9에서는 asyncio.wait_for() 사용
# 타임아웃 — 무한정 기다리지 않기
async def fetch_with_timeout(item_id, sem):
    async with sem:
        try:
            results = await asyncio.wait_for(fetch(item_id), timeout=3.0)
            return results
        except asyncio.TimeoutError:
            return {"id": item_id, "ok": False, "reason": "timeout"}


async def run_timeout():
    sem = asyncio.Semaphore(MAX_CONCURRENT)

    tasks = [fetch_with_timeout(i, sem) for i in range(60)]

    results = await asyncio.gather(*tasks)

    return results


timeout_results = asyncio.run(run_timeout())

print(f"Timeout 처리 결과: {len(timeout_results)}건")


# 재시도 처리
async def do_request(item_id):
    await asyncio.sleep(0.1)

    return {"id": item_id, "ok": True}


async def fetch_retry(item_id, sem, max_retries=3):
    for attempt in range(max_retries):
        try:
            async with sem:
                return await do_request(item_id)

        except Exception as e:
            if attempt == max_retries - 1:
                return {"id": item_id, "ok": False, "error": str(e)}
            wait = 2**attempt
            print(f"{item_id} 실패, {wait}초 후 재시도")
            await asyncio.sleep(wait)


async def run_retry():
    sem = asyncio.Semaphore(MAX_CONCURRENT)
    tasks = [fetch_retry(i, sem) for i in range(60)]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    ok = [r for r in results if not isinstance(r, Exception) and r.get("ok") is True]

    fail = [r for r in results if isinstance(r, Exception) or r.get("ok") is False]

    print(f"성공 {len(ok)}건 / 실패 {len(fail)}건")


asyncio.run(run_retry())
