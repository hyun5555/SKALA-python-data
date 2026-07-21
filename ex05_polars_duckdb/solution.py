"""동일한 CSV 집계를 Pandas, Polars, DuckDB로 실행하고 비교한다."""

from pathlib import Path
from time import perf_counter

import duckdb
import pandas as pd
import polars as pl


DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "events_large.csv"


def aggregate_with_pandas() -> tuple[pd.DataFrame, float]:
    start = perf_counter()
    frame = pd.read_csv(DATA_PATH)
    result = (
        frame.loc[frame["event_type"] == "purchase"]
        .groupby("event_type", as_index=False)
        .agg(cnt=("amount", "count"), avg=("amount", "mean"))
        .sort_values("cnt", ascending=False)
        .reset_index(drop=True)
    )
    return result, (perf_counter() - start) * 1_000


def aggregate_with_polars() -> tuple[pd.DataFrame, float]:
    start = perf_counter()
    result = (
        pl.scan_csv(DATA_PATH)
        .filter(pl.col("event_type") == "purchase")
        .group_by("event_type")
        .agg(
            pl.col("amount").count().alias("cnt"),
            pl.col("amount").mean().alias("avg"),
        )
        .sort("cnt", descending=True)
        .collect()
        .to_pandas()
    )
    return result, (perf_counter() - start) * 1_000


def aggregate_with_duckdb() -> tuple[pd.DataFrame, float]:
    start = perf_counter()
    result = duckdb.sql(
        """
        SELECT event_type, COUNT(amount) AS cnt, AVG(amount) AS avg
        FROM read_csv_auto(?)
        WHERE event_type = 'purchase'
        GROUP BY event_type
        ORDER BY cnt DESC
        """,
        params=[str(DATA_PATH)],
    ).df()
    return result, (perf_counter() - start) * 1_000


def normalized(frame: pd.DataFrame) -> pd.DataFrame:
    """엔진별 행 순서 차이를 제거해 같은 스키마로 비교한다."""
    return frame.sort_values("event_type").reset_index(drop=True)


def main() -> None:
    if not DATA_PATH.is_file():
        raise FileNotFoundError(f"입력 CSV를 찾을 수 없습니다: {DATA_PATH}")

    pandas_result, pandas_ms = aggregate_with_pandas()
    polars_result, polars_ms = aggregate_with_polars()
    duckdb_result, duckdb_ms = aggregate_with_duckdb()

    expected = normalized(pandas_result)
    pd.testing.assert_frame_equal(
        expected, normalized(polars_result), check_dtype=False, rtol=1e-9, atol=1e-9
    )
    pd.testing.assert_frame_equal(
        expected, normalized(duckdb_result), check_dtype=False, rtol=1e-9, atol=1e-9
    )
    print("\n세 엔진의 집계 결과가 동일합니다 (assert_frame_equal 통과).")
    print(expected.to_string(index=False))

    benchmarks = [
        ("Polars", polars_ms, "Lazy API · 멀티스레드"),
        ("DuckDB", duckdb_ms, "인프로세스 OLAP · SQL"),
        ("Pandas", pandas_ms, "단일 스레드 기준선"),
    ]
    print("\n엔진       실행시간       Pandas 대비  특징")
    print("-" * 78)
    for name, elapsed, feature in sorted(benchmarks, key=lambda row: row[1]):
        print(f"{name:<10} {elapsed:>9,.0f} ms {pandas_ms / elapsed:>10.1f}x  {feature}")

    measured_order = " < ".join(
        name for name, _, _ in sorted(benchmarks, key=lambda row: row[1])
    )
    print(f"\n측정 순서: {measured_order}")
    if polars_ms < duckdb_ms < pandas_ms:
        print("Polars < DuckDB < Pandas 순서를 확인했습니다.")
    else:
        print("목표 순서와 다릅니다. 실행 환경과 캐시 상태에 따라 시간은 달라질 수 있습니다.")


if __name__ == "__main__":
    main()
