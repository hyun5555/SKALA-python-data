"""CSV 매출을 분석하고 시간대별 테마가 적용된 HTML을 생성한다."""

from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import pandas as pd
from jinja2 import Environment, FileSystemLoader, select_autoescape

from config import CONFIG, Config

# 실행 시각을 오전, 오후, 저녁 테마로 변환
def get_time_theme(hour: int) -> dict[str, str]:
    
    if 5 <= hour < 12:
        return {
            "period": "오전",
            "greeting": "좋은 아침입니다! 오늘의 매출 현황을 확인하세요.",
            "primary": "#F59E0B",
            "background": "#FFFBEB",
            "emoji": "☀️",
        }
    if 12 <= hour < 18:
        return {
            "period": "오후",
            "greeting": "활기찬 오후입니다! 현재 매출 현황을 확인하세요.",
            "primary": "#2563EB",
            "background": "#EFF6FF",
            "emoji": "🏙️",
        }
    return {
        "period": "저녁",
        "greeting": "오늘도 수고하셨습니다. 하루 매출을 정리했습니다.",
        "primary": "#7C3AED",
        "background": "#F5F3FF",
        "emoji": "🌙",
    }

# 유효한 주문을 기준으로 KPI와 카테고리별 매출을 집계
def analyze_sales(frame: pd.DataFrame) -> dict[str, Any]:
    required = {"category", "quantity", "unit_price", "discount"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"필수 열이 없습니다: {', '.join(sorted(missing))}")

    quantity = pd.to_numeric(frame["quantity"], errors="coerce")
    unit_price = pd.to_numeric(frame["unit_price"], errors="coerce")
    discount = pd.to_numeric(frame["discount"], errors="coerce")
    valid = (
        frame["category"].notna()& quantity.gt(0)& unit_price.ge(0)& discount.between(0, 1))
    sales = frame.loc[valid].copy()
    sales["amount"] = quantity[valid] * unit_price[valid] * (1 - discount[valid])

    total = float(sales["amount"].sum())
    count = len(sales)
    
    by_category = (
        sales.groupby("category", as_index=False)["amount"]
        .sum()
        .sort_values("amount", ascending=False)
        .to_dict("records")
    )
    return {
        "kpi": {
            "총매출": round(total),
            "주문수": count,
            "평균주문액": round(total / count) if count else 0,
        },
        "by_category": by_category,
    }

# 데이터 읽기부터 HTML 저장까지 한 번에 수행
def create_report(cfg: Config = CONFIG, now: Optional[datetime] = None) -> Path:
    generated_at = now or datetime.now()
    result = analyze_sales(pd.read_csv(cfg.data_path))
    theme = get_time_theme(generated_at.hour)

    env = Environment(loader=FileSystemLoader(str(cfg.template_dir)), autoescape=select_autoescape(["html", "xml"]), )
    html = env.get_template("report.html").render(
        title=cfg.title,
        generated_at=generated_at.strftime("%Y-%m-%d %H:%M:%S"),
        theme=theme,
        **result,
    )
    cfg.output_dir.mkdir(parents=True, exist_ok=True)
    path = cfg.output_dir / f"time_report_{generated_at:%Y%m%d_%H%M%S}.html"
    path.write_text(html, encoding="utf-8")
    return path


if __name__ == "__main__":
    print(f"리포트 생성 완료: {create_report()}")
