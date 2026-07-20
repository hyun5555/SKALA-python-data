import asyncio
import csv

import pandas as pd

from pipeline import (
    compare_snapshots,
    extract,
    print_change_report,
    save_change_history,
    transform,
)


def test_category_is_normalized():
    valid, invalid = transform(
        [{"id": 1, "name": "A", "category": " FOOD ", "price": 10.0}]
    )

    assert valid[0].category == "food"
    assert invalid == []


def test_negative_price_is_invalid():
    valid, invalid = transform(
        [{"id": 1, "name": "A", "category": "food", "price": -10.0}]
    )

    assert valid == []
    assert len(invalid) == 1


def test_extract_limits_concurrency():
    active = 0
    peak = 0

    async def tracked_fetch(item_id):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return {
            "id": item_id,
            "name": "A",
            "category": "food",
            "price": 1.0,
        }

    result = asyncio.run(
        extract(range(8), max_concurrent=2, fetcher=tracked_fetch)
    )

    assert len(result) == 8
    assert peak <= 2


def test_extract_retries_after_temporary_error():
    attempts = 0

    async def flaky_fetch(item_id):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("temporary error")
        return {
            "id": item_id,
            "name": "A",
            "category": "food",
            "price": 1.0,
        }

    result = asyncio.run(extract([1], fetcher=flaky_fetch, max_retries=2))

    assert result[0]["id"] == 1
    assert attempts == 2


def test_compare_snapshots():
    previous = pd.DataFrame(
        [
            {"id": 1, "name": "A", "category": "food", "price": 10.0},
            {"id": 2, "name": "B", "category": "food", "price": 20.0},
            {"id": 3, "name": "C", "category": "drink", "price": 30.0},
        ]
    )
    current = pd.DataFrame(
        [
            {"id": 1, "name": "A", "category": "food", "price": 10.0},
            {"id": 2, "name": "B", "category": "food", "price": 25.0},
            {"id": 4, "name": "D", "category": "snack", "price": 40.0},
        ]
    )

    report = compare_snapshots(previous, current)

    assert report["summary"] == {
        "new": 1,
        "updated": 1,
        "deleted": 1,
        "unchanged": 1,
    }
    assert report["new"][0]["id"] == 4
    assert report["deleted"] == [3]
    assert report["updated"][0]["changes"]["price"] == {
        "before": 20.0,
        "after": 25.0,
    }


def test_print_report_and_accumulate_change_history(capsys, tmp_path):
    report = {
        "new": [{"id": 4, "name": "Product 4"}],
        "updated": [
            {
                "id": 2,
                "changes": {"price": {"before": 20.0, "after": 25.0}},
            }
        ],
        "deleted": [3],
        "summary": {"new": 1, "updated": 1, "deleted": 1, "unchanged": 1},
    }

    print_change_report(report)
    output = capsys.readouterr().out

    assert "[신규] ID=4" in output
    assert "[수정] ID=2, price: 20.0 → 25.0" in output
    assert "[삭제] ID=3" in output
    assert "변경 없음 1건" in output

    assert save_change_history(report, tmp_path) == 3
    assert save_change_history(report, tmp_path) == 3

    with (tmp_path / "change_history.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 6
    assert [row["type"] for row in rows[:3]] == ["new", "updated", "deleted"]
    assert rows[1]["field"] == "price"
    assert rows[1]["before"] == "20.0"
    assert rows[1]["after"] == "25.0"
