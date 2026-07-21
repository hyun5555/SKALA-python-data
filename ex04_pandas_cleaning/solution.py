"""판매 원천 데이터를 정제하고 여러 방식으로 집계하는 예제임."""

from pathlib import Path

import pandas as pd


DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "sales_raw.csv"


# 가격을 숫자형으로 바꾸고 잘못된 값 비움
def clean_price(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = df.copy()
    cleaned["unit_price"] = pd.to_numeric(cleaned["unit_price"], errors="coerce")
    cleaned.loc[cleaned["unit_price"] <= 0, "unit_price"] = pd.NA
    return cleaned


# 분석에 맞는 타입으로 통일
def normalize_types(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = df.copy()
    cleaned["order_date"] = pd.to_datetime(cleaned["order_date"], errors="coerce")
    cleaned["quantity"] = pd.to_numeric(cleaned["quantity"], errors="coerce")
    cleaned["discount"] = pd.to_numeric(cleaned["discount"], errors="coerce")
    cleaned["category"] = cleaned["category"].astype("category")
    cleaned["region"] = cleaned["region"].astype("category")
    return cleaned


# 결측값을 열 특성에 맞게 채우기
def fill_missing(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = df.copy()

    if isinstance(cleaned["region"].dtype, pd.CategoricalDtype):
        cleaned["region"] = cleaned["region"].cat.add_categories(["Unknown"])
    cleaned["region"] = cleaned["region"].fillna("Unknown")

    category_median = cleaned.groupby("category", observed=True)["unit_price"].transform(
        "median"
    )
    cleaned["unit_price"] = cleaned["unit_price"].fillna(category_median)

    for column in ["quantity", "discount"]:
        cleaned[column] = cleaned[column].fillna(cleaned[column].median())
    cleaned["order_date"] = cleaned["order_date"].fillna(cleaned["order_date"].median())
    return cleaned


# IQR 상한과 하한으로 이상치를 정제
def remove_outliers(df: pd.DataFrame, columns=("quantity", "unit_price")) -> pd.DataFrame:
    cleaned = df.copy()
    for column in columns:
        q1, q3 = cleaned[column].quantile([0.25, 0.75])
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        cleaned[column] = cleaned[column].clip(lower=lower, upper=upper)
    return cleaned


# 모든 정제 단계를 순서대로 실행
def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = clean_price(df)
    cleaned = normalize_types(cleaned)
    cleaned = fill_missing(cleaned)
    cleaned = remove_outliers(cleaned)
    cleaned["amount"] = (
        cleaned["quantity"]
        * cleaned["unit_price"]
        * (1 - cleaned["discount"])
    )
    return cleaned


# 세 가지 방식으로 집계
def make_summaries(df: pd.DataFrame):
    group_summary = (
        df.groupby("category", observed=True)
        .agg(
            주문수=("order_id", "count"),
            평균가격=("unit_price", "mean"),
            총판매액=("amount", "sum"),
        )
        .round(1)
    )

    pivot_summary = df.pivot_table(
        index="category",
        columns="region",
        values="amount",
        aggfunc="sum",
        fill_value=0,
        observed=True,
    ).round(1)

    category_info = pd.DataFrame(
        {
            "category": ["Beauty", "Electronics", "Fashion", "Food", "Home"],
            "manager": ["김민지", "이준호", "박서연", "최지훈", "정다은"],
        }
    )
    merged_summary = group_summary.reset_index().merge(
        category_info, on="category", how="left", validate="one_to_one"
    )
    return group_summary, pivot_summary, merged_summary


# 정제 전후와 집계 결과를 출력
def main() -> None:
    raw = pd.read_csv(DATA_PATH)
    before_missing = int(raw.isna().sum().sum())
    before_max = raw["quantity"].max()

    df = clean_data(raw)
    group_summary, pivot_summary, merged_summary = make_summaries(df)

    print("=== 정제 전후 비교 ===")
    print(f"전체 결측 개수: {before_missing:,}건 -> {int(df.isna().sum().sum()):,}건")
    print(f"quantity max: {before_max:g} -> {df['quantity'].max():g}")
    print("\n=== 정제 후 타입 ===")
    print(df.dtypes)
    print("\n=== groupby.agg 결과 ===")
    print(group_summary)
    print("\n=== pivot_table 결과 ===")
    print(pivot_summary)
    print("\n=== merge 결과 ===")
    print(merged_summary.to_string(index=False))


if __name__ == "__main__":
    main()
