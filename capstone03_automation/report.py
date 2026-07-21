"""매출 데이터를 집계하고 HTML 리포트로 렌더링한다."""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd
from jinja2 import Environment, FileSystemLoader, select_autoescape

try:
    from .config import CONFIG, Config
except ImportError:
    # 직접 실행 호환성
    from config import CONFIG, Config


RAW_AMOUNT_COLUMNS = {"quantity", "unit_price", "discount"}

#데이터프레임을 KPI와 카테고리별 매출로 집계
def aggregate(df: pd.DataFrame, top_n: int = 10) -> Dict[str, Any]:
    
    # 필수 열 검증
    if "category" not in df.columns:
        raise ValueError("필수 열이 없습니다: category")

    # 매출액 정규화
    if "amount" in df.columns:
        amounts = pd.to_numeric(df["amount"], errors="coerce")
        valid = amounts.notna() & amounts.ge(0) & df["category"].notna()
    else:
        missing = RAW_AMOUNT_COLUMNS - set(df.columns)
        if missing:
            names = ", ".join(sorted(missing | {"amount"}))
            raise ValueError(f"매출 계산에 필요한 열이 없습니다: {names}")
        quantity = pd.to_numeric(df["quantity"], errors="coerce")
        unit_price = pd.to_numeric(df["unit_price"], errors="coerce")
        discount = pd.to_numeric(df["discount"], errors="coerce")
        amounts = quantity * unit_price * (1 - discount)
        valid = (
            quantity.gt(0)
            & unit_price.ge(0)
            & discount.between(0, 1)
            & df["category"].notna()
        )

    # 유효 주문 데이터
    normalized = df.loc[valid].assign(amount=amounts.loc[valid])
    amounts = normalized["amount"]
    average = float(amounts.mean()) if not normalized.empty else 0.0
    return {
        "kpi": {
            "총매출": int(amounts.sum()),
            "주문수": len(normalized),
            "평균주문액": round(average, 1),
        },
        "by_category": (
            normalized.groupby("category", observed=True, dropna=False)["amount"]
            .sum()
            .sort_values(ascending=False)
            .head(top_n)
            .reset_index()
            .to_dict("records")
        ),
    }

# 집계 결과를 타임스탬프가 붙은 HTML 파일로 저장
def render(data: Dict[str, Any], cfg: Config, now: Optional[datetime] = None) -> Path:
    
    # Jinja2 렌더링 환경
    generated_at = now or datetime.now()
    env = Environment(
        loader=FileSystemLoader(str(cfg.template_dir)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("report.html")
    html = template.render(
        title=cfg.title,
        generated_at=generated_at.strftime("%Y-%m-%d %H:%M:%S"),
        **data,
    )

    # HTML 출력 파일
    cfg.output_dir.mkdir(parents=True, exist_ok=True)
    output_path = cfg.output_dir / f"report_{generated_at:%Y%m%d_%H%M%S}.html"
    output_path.write_text(html, encoding="utf-8")
    return output_path

# 데이터 읽기부터 HTML 저장까지 한 번 실행하는 공통 진입
def run_once(cfg: Config = CONFIG, now: Optional[datetime] = None) -> Path:
    
    # 공통 리포트 작업
    frame = pd.read_csv(cfg.data_path)
    return render(aggregate(frame, cfg.top_n), cfg, now)


if __name__ == "__main__":
    print(run_once())
