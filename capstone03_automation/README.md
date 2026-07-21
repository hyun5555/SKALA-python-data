# 분석 자동화 · 리포트 생성

모든 실행 방식은 `report.run_once()`를 호출하므로 동일한 HTML 리포트를 만듭니다.

```bash
# 단일 리포트 생성
python report.py

# 외부 의존성 없는 60초 반복
python run_scheduler.py --interval 60

# 외부 의존성 없는 매일 09:00 실행
python run_scheduler.py --daily-at 09:00

# schedule 기반 선언적 매일 09:00 실행
python run_scheduler.py --schedule 09:00

# 세 실행 방식의 HTML 결과 동일성 검증
python run_scheduler.py --verify
```

반복 실행은 `Ctrl+C`로 중지합니다. 의존성은 다음 명령으로 설치합니다.

```bash
python -m pip install -r requirements.txt
```

## cron 무인 실행

`crontab.example`의 경로와 Python 실행 경로를 운영 환경에 맞게 수정한 뒤 등록합니다.

```bash
crontab -e
```

예시는 매일 오전 9시에 실행하며 표준 출력과 오류를 `output/cron.log`에 누적합니다. cron은 셸 환경이 제한적이므로 프로젝트의 가상환경을 사용한다면 `/usr/bin/env python3` 대신 가상환경 Python의 절대 경로를 지정합니다.

## 동일 결과 증명

`run_scheduler.py --verify`는 루프, schedule, cron이 호출하는 공통 리포트 작업을 같은 데이터와 같은 시각으로 각각 렌더링합니다. 생성된 HTML 세 개의 SHA-256 해시가 모두 같으면 `동일 결과: PASS`를 출력합니다.
