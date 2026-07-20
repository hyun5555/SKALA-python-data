# pipeline.py

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import ValidationError

from models import Product

Record = dict[str, Any]
Fetcher = Callable[[int], Awaitable[Record]]

MAX_CONCURRENT = 10
MAX_RETRIES = 3


# Transform 부터 만든다
def transform(raw: list[dict]) -> tuple[list, list]:

    valid, invalid = [], []

    for row in raw:
        try:
            valid.append(Product.model_validate(row))

        except ValidationError as e:
            invalid.append({"data": row, "errors": e.errors()})

    if len(valid) + len(invalid) != len(raw):
        raise RuntimeError(
            "record count mismatch after transform"
        )  # 이건 또 왜 하는 거야...
    return valid, invalid


# Extract — 실습 3의 코드를 함수로 옮겨오기
async def do_request(
    item_id: int,
) -> Record: 
    await asyncio.sleep(0.01)
    return {
        "id": item_id,
        "name": f"Product {item_id}",
        "category": " FOOD " if item_id % 2 else "DRINK",
        "price": float(item_id + 1),
    }

async def fetch_retry(
    item_id: int,
    sem: asyncio.Semaphore,
    *,
    fetcher: Fetcher = do_request,
    max_retries: int = MAX_RETRIES,
) -> Record:
    for attempt in range(max_retries):
        try:
            async with sem:
                return await fetcher(item_id)
        except Exception as exc:
            if attempt == max_retries - 1:
                return {"id": item_id, "_extract_error": str(exc)}
            await asyncio.sleep(2**attempt)

    raise RuntimeError("unreachable")


# max_concurrent = 10, max_retries = 3
async def extract(
    item_ids: list[int],
    *,
    max_concurrent: int = MAX_CONCURRENT,
    fetcher: Fetcher = do_request,
    max_retries: int = MAX_RETRIES,
) -> list[dict]:
    sem = asyncio.Semaphore(max_concurrent)

    tasks = [
        fetch_retry(
            item_id,
            sem,
            fetcher=fetcher,
            max_retries=max_retries,
        )
        for item_id in item_ids
    ]

    results = await asyncio.gather(*tasks, return_exceptions=True)
    return [r for r in results if not isinstance(r, Exception)]


# Load —DataFrame 으로 만들고 CSV·Parquet 저장
def load(
    valid: list,
    out_dir: str | Path = "output",
) -> pd.DataFrame:
    destination = Path(out_dir)
    destination.mkdir(parents=True, exist_ok=True)

    df = pd.DataFrame([v.model_dump() for v in valid])  # ★ v2 문법

    df.to_csv(f"{out_dir}/products.csv", index=False)
    df.to_parquet(f"{out_dir}/products.parquet", index=False)

    return df


# test_pqrquet_roundtrip()에서 DataFrame으로 받고 있음
async def run(
    item_ids: list[int],
    output_dir: str | Path = "output",
    fetcher: Fetcher = do_request,
) -> tuple[pd.DataFrame, list[Record]]:
    raw = await extract(item_ids, fetcher=fetcher)  # E
    valid, invalid = transform(raw)  # T
    df = await asyncio.to_thread(
        load,
        valid,
        output_dir,
    )

    print(f"수집 {len(raw)}건 / 유효 {len(valid)}건 / 무효 {len(invalid)}건")

    return df, invalid


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=60)
    parser.add_argument("--output-dir", default="output")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    asyncio.run(run(range(args.count), output_dir=args.output_dir))
