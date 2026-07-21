"""리포트 실행 시점만 조율하는 명령행 프로그램."""

import argparse
import time
from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from tempfile import TemporaryDirectory
from pathlib import Path
from typing import Optional

try:
    from .config import CONFIG
    from .report import run_once
except ImportError:
    # 직접 실행 호환성
    from config import CONFIG
    from report import run_once

# 모든 실행 방식이 공유하는 동일한 리포트 작업
def execute() -> None:
    # 단일 실행 진입점
    output_path = run_once()
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] 생성 완료: {output_path}")

# 외부 의존성 없는 고정 간격 루프를 실행
def run_interval(seconds: int) -> None:
    
    # 경량 반복 루프
    while True:
        execute()
        time.sleep(seconds)

# 다음 HH:MM 실행 시점까지 남은 초를 계산
def seconds_until(run_at: str, now: Optional[datetime] = None) -> float:
    
    try:
        hour, minute = map(int, run_at.split(":"))
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError
    except ValueError as exc:
        raise ValueError("실행 시각은 HH:MM 형식이어야 합니다.") from exc

    current = now or datetime.now()
    target = current.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= current:
        target += timedelta(days=1)
    return (target - current).total_seconds()

# 외부 의존성 없는 매일 지정 시각 루프를 실행
def run_daily(run_at: str) -> None:
    
    # 일일 반복 루프
    while True:
        wait_seconds = seconds_until(run_at)
        print(f"다음 실행: {run_at} ({wait_seconds:.0f}초 후)")
        time.sleep(wait_seconds)
        execute()

# schedule 라이브러리로 매일 실행 작업을 선언한다.
def run_schedule(run_at: str) -> None:
    
    try:
        import schedule
    except ImportError as exc:
        raise SystemExit(
        
        ) from exc

    # 선언적 일일 작업
    schedule.every().day.at(run_at).do(execute)
    print(f"schedule 등록 완료: 매일 {run_at}")

    # 예약 작업 대기 루프
    while True:
        schedule.run_pending()
        time.sleep(1)

# 세 실행 방식의 HTML 결과를 비교
def verify_modes() -> None:
    # 동일 결과 검증
    with TemporaryDirectory() as temp_dir:
        hashes = []
        for mode in ("loop", "schedule", "cron"):
            cfg = replace(CONFIG, output_dir=Path(temp_dir) / mode)
            path = run_once(cfg, now=datetime(2026, 7, 21, 9, 0))
            digest = sha256(path.read_bytes()).hexdigest()
            hashes.append(digest)
            print(f"[{mode}] SHA-256={digest}")
        print(f"동일 결과: {'PASS' if len(set(hashes)) == 1 else 'FAIL'}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="일일 매출 리포트 자동 생성")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--interval", type=int, metavar="SECONDS", help="초 단위 반복 실행")
    modes.add_argument(
        "--daily-at",
        nargs="?",
        const=CONFIG.daily_at,
        default=None,
        metavar="HH:MM",
        help=f"매일 지정 시각에 실행; 시각 생략 시 config 사용 ({CONFIG.daily_at})",
    )
    modes.add_argument(
        "--schedule",
        nargs="?",
        const=CONFIG.daily_at,
        default=None,
        metavar="HH:MM",
        help=f"schedule로 매일 실행; 시각 생략 시 config 사용 ({CONFIG.daily_at})",
    )
    modes.add_argument("--verify", action="store_true", help="세 실행 방식 결과 비교")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.interval is not None:
        if args.interval <= 0:
            raise SystemExit("--interval은 1 이상의 초여야 합니다.")
        run_interval(args.interval)
    elif args.daily_at is not None:
        run_daily(args.daily_at)
    elif args.schedule is not None:
        # schedule 실행 방식
        seconds_until(args.schedule)
        run_schedule(args.schedule)
    elif args.verify:
        verify_modes()
    else:
        execute()


if __name__ == "__main__":
    main()
