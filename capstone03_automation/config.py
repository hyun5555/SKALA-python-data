"""리포트 자동화에서 사용하는 불변 설정."""

from dataclasses import dataclass
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
WORKSPACE_DIR = PROJECT_DIR.parent

# 설정값을 한곳에 모으고 실행 중 변경되지 않도록 보호한다.
@dataclass(frozen=True)
class Config:
    

    data_path: Path = WORKSPACE_DIR / "data" / "sales_raw.csv"
    template_dir: Path = PROJECT_DIR / "templates"
    output_dir: Path = PROJECT_DIR / "output"
    title: str = "일일 매출 리포트"
    top_n: int = 10
    daily_at: str = "09:00"

    def __post_init__(self) -> None:
        # 설정값 검증
        if self.top_n <= 0:
            raise ValueError("top_n은 1 이상이어야 합니다.")


CONFIG = Config()
