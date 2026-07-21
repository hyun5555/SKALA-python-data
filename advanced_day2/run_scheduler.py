"""지정한 시각에 시간대별 리포트를 매일 자동 생성한다."""

import argparse
import time
from datetime import datetime, timedelta

from config import CONFIG
from report import create_report


def seconds_until(run_at: str) -> float:
    try:
        hour, minute = map(int, run_at.split(":"))
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError
    except ValueError as exc:
        raise ValueError("실행 시각은 HH:MM 형식이어야 합니다.") from exc

    now = datetime.now()
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


def run_daily(run_at: str) -> None:
    while True:
        wait_seconds = seconds_until(run_at)
        print(f"다음 실행: {run_at} ({wait_seconds:.0f}초 후)")
        time.sleep(wait_seconds)
        print(f"리포트 생성 완료: {create_report()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="시간대별 매출 리포트 자동 생성")
    parser.add_argument("--daily-at", default=CONFIG.daily_at, metavar="HH:MM")
    args = parser.parse_args()
    seconds_until(args.daily_at)
    run_daily(args.daily_at)
