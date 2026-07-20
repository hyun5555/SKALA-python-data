"""상품 스냅샷의 신규·수정·삭제를 추적하는 비동기 ETL."""

from __future__ import annotations

import argparse
import asyncio
import csv
from collections.abc import Awaitable, Callable, Iterable
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import ValidationError

from models import Product

Record = dict[str, Any]
Fetcher = Callable[[int], Awaitable[Record]]

MAX_CONCURRENT = 10
MAX_RETRIES = 3
COMPARE_COLUMNS = ["name", "category", "price"]


def transform(raw: list[Record]) -> tuple[list[Product], list[Record]]:
    valid: list[Product] = []
    invalid: list[Record] = []

    for row in raw:
        try:
            valid.append(Product.model_validate(row))
        except ValidationError as exc:
            invalid.append({"data": row, "errors": exc.errors()})

    return valid, invalid


async def do_request(item_id: int) -> Record:
    """첫 실행에서 사용할 기준 상품 데이터를 만든다."""
    await asyncio.sleep(0.01)
    return {
        "id": item_id,
        "name": f"Product {item_id}",
        "category": " FOOD " if item_id % 2 else "DRINK",
        "price": float(item_id + 1),
    }

# 변경 감지 시연을 위해 일부 상품 값을 바끔
async def do_changed_request(item_id: int) -> Record:
    
    row = await do_request(item_id)

    if item_id == 2:
        row["price"] = 9999.0
    if item_id == 3:
        row["category"] = "dessert"

    return row


async def fetch_retry(item_id: int, sem: asyncio.Semaphore, *, fetcher: Fetcher = do_request, max_retries: int = MAX_RETRIES,) -> Record:
    for attempt in range(max_retries):
        try:
            async with sem:
                return await fetcher(item_id)
        except Exception as exc:
            if attempt == max_retries - 1:
                return {"id": item_id, "_extract_error": str(exc)}
            await asyncio.sleep(2**attempt)

    raise RuntimeError("unreachable")


async def extract(item_ids: Iterable[int], *, max_concurrent: int = MAX_CONCURRENT,
                  fetcher: Fetcher = do_request, max_retries: int = MAX_RETRIES,) -> list[Record]:
    sem = asyncio.Semaphore(max_concurrent)
    tasks = [fetch_retry(item_id, sem, fetcher=fetcher, max_retries=max_retries,)
        for item_id in item_ids]
    return await asyncio.gather(*tasks)

####추가된 코드####
def compare_snapshots(previous: pd.DataFrame, current: pd.DataFrame) -> dict:
    previous_by_id = previous.set_index("id")
    current_by_id = current.set_index("id")

    previous_ids = set(previous_by_id.index)
    current_ids = set(current_by_id.index)
    new_ids = current_ids - previous_ids
    deleted_ids = previous_ids - current_ids
    common_ids = previous_ids & current_ids

    new_records = []
    updated_records = []
    unchanged_count = 0

    for item_id in sorted(new_ids):
        row = current_by_id.loc[item_id]
        new_records.append({"id": int(item_id), "name": row["name"]})

    for item_id in sorted(common_ids):
        before = previous_by_id.loc[item_id]
        after = current_by_id.loc[item_id]
        changes = {}

        for column in COMPARE_COLUMNS:
            if before[column] != after[column]:
                changes[column] = {"before": before[column], "after": after[column],}

        if changes:
            updated_records.append({"id": int(item_id), "changes": changes})
        else:
            unchanged_count += 1

    return {
        "new": new_records,
        "updated": updated_records,
        "deleted": [int(item_id) for item_id in sorted(deleted_ids)],
        "summary": {
            "new": len(new_records),
            "updated": len(updated_records),
            "deleted": len(deleted_ids),
            "unchanged": unchanged_count,
        },
    }


def print_change_report(report: dict) -> None:
    print("\n=== 상품 변경 내역 ===")

    for row in report["new"]:
        print(f"[신규] ID={row['id']}, {row['name']}")

    for row in report["updated"]:
        for field, change in row["changes"].items():
            print(f"[수정] ID={row['id']}, {field}: " f"{change['before']} → {change['after']}")

    for item_id in report["deleted"]:
        print(f"[삭제] ID={item_id}")

    summary = report["summary"]
    print(
        f"\n신규 {summary['new']}건 / "
        f"수정 {summary['updated']}건 / "
        f"삭제 {summary['deleted']}건 / "
        f"변경 없음 {summary['unchanged']}건"
    )


def save_change_history(report: dict, output_dir: str | Path) -> int:
    """이번 실행의 변경 사항을 CSV 파일에 누적하고 저장 건수를 반환한다."""
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    history_path = destination / "change_history.csv"
    changed_at = datetime.now().astimezone().isoformat(timespec="seconds")
    rows = []

    for record in report["new"]:
        rows.append(
            {
                "changed_at": changed_at,
                "type": "new",
                "id": record["id"],
                "field": "name",
                "before": "",
                "after": record["name"],
            }
        )

    for record in report["updated"]:
        for field, change in record["changes"].items():
            rows.append(
                {
                    "changed_at": changed_at,
                    "type": "updated",
                    "id": record["id"],
                    "field": field,
                    "before": change["before"],
                    "after": change["after"],
                }
            )

    for item_id in report["deleted"]:
        rows.append(
            {
                "changed_at": changed_at,
                "type": "deleted",
                "id": item_id,
                "field": "",
                "before": "",
                "after": "",
            }
        )

    if not rows:
        return 0

    fieldnames = ["changed_at", "type", "id", "field", "before", "after"]
    needs_header = not history_path.exists() or history_path.stat().st_size == 0

    with history_path.open("a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        if needs_header:
            writer.writeheader()
        writer.writerows(rows)

    return len(rows)


def load_previous_snapshot(output_dir: str | Path) -> pd.DataFrame | None:
    path = Path(output_dir) / "products.parquet"
    return pd.read_parquet(path) if path.exists() else None


def load(valid: list[Product], output_dir: str | Path = "output") -> pd.DataFrame:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame([product.model_dump() for product in valid])
    df.to_csv(destination / "products.csv", index=False)
    df.to_parquet(destination / "products.parquet", index=False)
    return df

# 새 결과를 저장하기 전에 직전 스냅샷부터 읽기
async def run(item_ids: Iterable[int], output_dir: str | Path = "output", fetcher: Fetcher = do_request,) -> tuple[pd.DataFrame, list[Record]]:
    previous = load_previous_snapshot(output_dir)
    raw = await extract(item_ids, fetcher=fetcher)
    valid, invalid = transform(raw)
    current = pd.DataFrame([product.model_dump() for product in valid])

    if previous is None:
        print("첫 실행: 비교할 이전 스냅샷이 없습니다.")
    else:
        report = compare_snapshots(previous, current)
        print_change_report(report)
        saved_count = save_change_history(report, output_dir)
        print(f"변경 이력 {saved_count}건 저장: {Path(output_dir) / 'change_history.csv'}")

    df = await asyncio.to_thread(load, valid, output_dir)
    print(f"수집 {len(raw)}건 / 유효 {len(valid)}건 / 무효 {len(invalid)}건")
    return df, invalid


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--changed", action="store_true",  help="ID 2의 가격과 ID 3의 카테고리를 변경합니다.",)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    selected_fetcher = do_changed_request if args.changed else do_request
    asyncio.run(run(range(args.count), output_dir=args.output_dir, fetcher=selected_fetcher,))
