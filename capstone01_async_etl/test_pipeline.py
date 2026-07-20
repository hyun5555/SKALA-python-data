"""Tests for the asynchronous ETL pipeline."""

import asyncio

import pandas as pd

from pipeline import extract, transform


def test_category_lowercase():
    valid, invalid = transform(
        [{"id": 1, "name": "A", "category": " FOOD ", "price": 10}]
    )
    assert valid[0].category == "food"
    assert invalid == []


def test_negative_price_is_invalid():
    valid, invalid = transform(
        [{"id": 1, "name": "A", "category": "food", "price": -5}]
    )
    assert valid == []
    assert len(invalid) == 1


def test_valid_and_invalid_counts_match_input():
    # 정상1, 정상2, 오염1
    rows = [
        {"id": 1, "name": "A", "category": "food", "price": 10},
        {"id": 2, "name": "B", "category": "drink", "price": -1},
        {"id": 3, "name": "C", "category": "snack", "price": 2.75},
    ]
    valid, invalid = transform(rows)
    assert len(valid) + len(invalid) == len(rows)


def test_extract_limits_concurrency():
    active = 0
    peak = 0

    async def tracked_fetch(item_id):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return {"id": item_id, "name": "A", "category": "food", "price": 1}

    result = asyncio.run(extract(range(8), max_concurrent=2, fetcher=tracked_fetch))
    assert len(result) == 8
    assert peak <= 2


def test_extract_retries():
    attempts = 0

    async def flaky_fetch(item_id):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("temporary")
        return {"id": item_id, "name": "A", "category": "food", "price": 1}

    result = asyncio.run(extract([1], fetcher=flaky_fetch, max_retries=2))
    assert result[0]["id"] == 1
    assert attempts == 2


def test_parquet_roundtrip(tmp_path):  # tmp_path = pytest 임시 폴더
    df = pd.DataFrame({"id": [1, 2], "price": [10.5, 20.0]})
    p = tmp_path / "test.parquet"
    df.to_parquet(p, index=False)
    back = pd.read_parquet(p)
    pd.testing.assert_frame_equal(df, back)
