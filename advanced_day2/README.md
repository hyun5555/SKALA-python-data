# 시간대별 맞춤형 매출 리포트 자동 생성

## 주제와 목적

CSV 매출을 자동 분석해 HTML 리포트로 저장하고, 실행 시각에 따라 오전·오후·저녁의 인사말과 색상을 다르게 적용한다. 같은 데이터도 확인하는 시간에 어울리는 화면을 제공하는 것이 목적이다.

## 동작 흐름

`sales.csv 읽기 → 유효 데이터 검사 → KPI 및 카테고리 매출 집계 → 시간대 테마 선택 → Jinja2 HTML 생성 → output 저장`

## 실행

```bash
cd advanced_day2
python3 -m pip install -r requirements.txt
python3 report.py
```

매일 지정 시각에 자동 실행하려면 다음과 같이 실행한다.

```bash
python3 run_scheduler.py --daily-at 09:00
```

## 핵심 코드 구조

- `report.py/get_time_theme()`: 시간대별 메시지와 색상 결정
- `report.py/analyze_sales()`: 총매출, 주문수, 평균주문액, 카테고리별 매출 분석
- `report.py/create_report()`: 분석과 템플릿 렌더링을 연결하고 HTML 저장
- `run_scheduler.py`: 매일 지정 시각에 `create_report()` 호출
- `templates/report.html`: 분석 결과와 시간대 테마를 표시
