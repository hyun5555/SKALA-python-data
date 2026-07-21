import pandas as pd

from solution import clean_price, fill_missing, normalize_types, remove_outliers


# 잘못된 가격이 결측값으로 바뀌는지 확인함
def test_clean_price():
    df = pd.DataFrame({"unit_price": ["100", "bad", -10]})
    result = clean_price(df)
    assert result["unit_price"].iloc[0] == 100
    assert result["unit_price"].isna().sum() == 2


# 숫자와 날짜와 범주 타입을 확인함
def test_normalize_types():
    df = pd.DataFrame(
        {
            "order_date": ["2025-01-01"],
            "quantity": ["2"],
            "discount": ["0.1"],
            "category": ["Food"],
            "region": ["Seoul"],
        }
    )
    result = normalize_types(df)
    assert pd.api.types.is_datetime64_any_dtype(result["order_date"])
    assert pd.api.types.is_numeric_dtype(result["quantity"])
    assert isinstance(result["category"].dtype, pd.CategoricalDtype)


# 지역과 가격 결측값이 채워지는지 확인함
def test_fill_missing():
    df = pd.DataFrame(
        {
            "order_date": pd.to_datetime(["2025-01-01", "2025-01-02"]),
            "category": pd.Series(["Food", "Food"], dtype="category"),
            "region": pd.Series(["Seoul", None], dtype="category"),
            "unit_price": [100.0, None],
            "quantity": [1.0, 2.0],
            "discount": [0.0, 0.1],
        }
    )
    result = fill_missing(df)
    assert result.isna().sum().sum() == 0
    assert result.loc[1, "region"] == "Unknown"
    assert result.loc[1, "unit_price"] == 100


# 큰 이상치가 IQR 상한으로 내려가는지 확인함
def test_remove_outliers():
    df = pd.DataFrame({"quantity": [1, 2, 3, 4, 100]})
    result = remove_outliers(df, columns=("quantity",))
    assert result["quantity"].max() == 7
