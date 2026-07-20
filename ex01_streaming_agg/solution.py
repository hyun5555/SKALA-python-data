# 대용량 로그 스트리밍 집계
"""
이 실습에서는 파일을 한 줄씩 흘려보내며(스트리밍) 필요
한 지표만 그때그때 누적하는'제너레이터' 방식 사용
데이터가 아무리 커져도 메모리 사용량이 늘지 않는 O(1) 처리의 원리를 이해
"""

import csv
import gc
import tracemalloc
from collections import Counter
from functools import reduce


# 앞 5줄만 출력해서 컬럼 이름과 형태를 확인
print("\n로그 파일 샘플 (상위 5건)")
print("-" * 60)

with open("data/web_logs.csv", newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)

    for i, row in enumerate(reader, start=1):
        print(
            f"[{i}] {row['timestamp']} | {row['status']} | {row['path']} | {row['ip']}"
        )

        if i >= 5:
            break

print("-" * 60)


def read_logs(path):
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)  # 각 컬럼 명을 딕셔너리로 변환
        for row in reader:
            yield row


gen = read_logs("data/web_logs.csv")

print("\nGenerator 샘플 데이터")
print("-" * 60)

for i in range(3):
    row = next(gen)

    print(
        f"[{i + 1}] "
        f"시간={row['timestamp']} | "
        f"상태={row['status']} | "
        f"경로={row['path']} | "
        f"IP={row['ip']}"
    )

print("-" * 60)


status_counter = Counter()
total = 0

for row in read_logs("data/web_logs.csv"):
    total += 1
    status_counter[row["status"]] += 1

print("총 건수: ", total)
print(status_counter.most_common(5))

# 지표를 늘린다 — 경로별 · 시간대별 · IP별
# -> 파일을 4번 읽는 게 아니라 1번 읽고 4개를 채우는 것

total = 0
by_status = Counter()
by_path = Counter()
by_hour = Counter()
by_ip = Counter()

for row in read_logs("data/web_logs.csv"):
    total += 1
    by_status[row["status"]] += 1
    by_path[row["path"]] += 1
    by_ip[row["ip"]] += 1
    hour = row["timestamp"][11:13]
    by_hour[hour] += 1

# 5xx 비율 계산 — 체크포인트 맞추기 -> 상태코드가 문자열일 수 있으니 int로 변환해서 비교
err_5xx = sum(c for s, c in by_status.items() if str(s).startswith("5"))
ratio = err_5xx / total * 100
print(f"5xx: {err_5xx}건 ({ratio:.1f}%)")


# fold 패턴 — functools.reduce 로 '누적'을 함수화
def fold(acc, row):
    # 누적기(acc)에 row 하나를 반영해서 돌려줌
    acc["total"] += 1
    acc["status"][row["status"]] += 1
    return acc


init = {"total": 0, "status": Counter()}
result = reduce(fold, read_logs("data/web_logs.csv"), init)
print(result["total"])

# 리포트로 예쁘게 출력
# 리포트 출력
print("\n" + "=" * 45)
print("웹 로그 집계 결과")
print("=" * 45)

print(f"총 요청 수 : {total:,}")
print(f"5xx 오류율 : {ratio:.1f}%")

# 상태 코드별 요약
print("\n상태 코드별 요약")
print("-" * 45)
for status, cnt in sorted(by_status.items()):
    print(f"  {status:<10} {cnt:>7,}건")

# 시간대별 요약 (TOP 5)
print("\n시간대별 요청 TOP 5")
print("-" * 45)
for hour, cnt in by_hour.most_common(5):
    print(f"  {hour}시{'':<7} {cnt:>7,}건")

# 인기 경로
print("\n인기 경로 TOP 5")
print("-" * 45)
for path, cnt in by_path.most_common(5):
    print(f"  {path:<20} {cnt:>7,}건")

# 접속 IP
print("\n접속 상위 IP TOP 5")
print("-" * 45)
for ip, cnt in by_ip.most_common(5):
    print(f"  {ip:<20} {cnt:>7,}회")

print("=" * 45)


# 한 걸음 더: tracemalloc으로 메모리 비교하기

# 1. readlines() 버전: 파일 전체를 리스트로 메모리에 올린다.
gc.collect()
tracemalloc.start()

with open("data/web_logs.csv", newline="", encoding="utf-8") as f:
    lines = f.readlines()

reader = csv.DictReader(lines)
readlines_status = Counter()
for row in reader:
    readlines_status[row["status"]] += 1

current, readlines_peak = tracemalloc.get_traced_memory()
print(f"\nreadlines() 최대 메모리: {readlines_peak / 1024 / 1024:.2f} MB")
tracemalloc.stop()

# readlines()가 만든 큰 리스트를 지운 후 다음 방식을 측정한다.
del lines, reader
gc.collect()

# 2. 제너레이터 버전: 한 행씩 읽고 바로 집계한다.
tracemalloc.start()

generator_status = Counter()
for row in read_logs("data/web_logs.csv"):
    generator_status[row["status"]] += 1

current, generator_peak = tracemalloc.get_traced_memory()
print(f"제너레이터 최대 메모리: {generator_peak / 1024 / 1024:.2f} MB")
tracemalloc.stop()

# 두 방식이 동일하게 집계했는지 확인한다.
assert readlines_status == generator_status
print(f"메모리 차이: {readlines_peak / generator_peak:.1f}배")
