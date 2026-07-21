"""시간대별 매출 리포트의 경로와 실행 설정."""

from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Config:
    data_path: Path = BASE_DIR / "data" / "sales.csv"
    template_dir: Path = BASE_DIR / "templates"
    output_dir: Path = BASE_DIR / "output"
    title: str = "시간대별 맞춤형 매출 리포트"
    daily_at: str = "09:00"


CONFIG = Config()
