import json
from pydantic import BaseModel, Field, field_validator, ValidationError, EmailStr

# JSON 파일 불러오기
with open("data/api_response.json", encoding="utf-8") as f:
    data = json.load(f)

# 실제 사요앚 데이터 리스트
rows = data["results"]

print("전체 건수:", len(rows))


# 중첩 모델 정의
class Profile(BaseModel):
    country: str = Field(min_length=2, max_length=2)  # ISO 3166-1 alpha-2
    tier: str
    score: float = Field(ge=0, le=100)  # 0~100 범위

    @field_validator("country")
    @classmethod
    def validate_country(cls, v: str) -> str:
        v = v.strip().upper()

        if len(v) != 2 or not v.isalpha():
            raise ValueError(
                "country는 알파벳 2자리 ISO 3166-1 alpha-2 형식이어야 합니다"
            )
        return v

    @field_validator("tier")
    @classmethod
    def validate_tier(cls, v: str) -> str:
        v = v.strip().lower()

        allowed_tiers = {
            "free",
            "pro",
            "enterprise",
            "premium",
        }

        if v not in allowed_tiers:
            raise ValueError(f"tier는 {sorted(allowed_tiers)} 중 하나여야 합니다")

        return v


# 사용자 모델 정의
class User(BaseModel):
    id: int = Field(gt=0)  # 양수여야 함
    username: str = Field(min_length=3, max_length=30)  # 1~50자
    age: int = Field(ge=0, le=120)  # 0~120 범위
    email: EmailStr
    is_active: bool
    signup_date: str  # YYYY-MM-DD 형식
    profile: Profile
    tags: list[str] = Field(default_factory=list)  # 기본값: 빈 리스트

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("username은 비어 있을 수 없습니다")

        return value


# 전체 데이터 검증
valid: list[User] = []
invalid: list[dict] = []

for i, row in enumerate(rows):
    try:
        user = User.model_validate(row)
        valid.append(user)

    except ValidationError as e:
        invalid.append(
            {
                "index": i,
                "data": row,
                "errors": e.errors(),
            }
        )


# 검증 결과 요약
print()
print("=" * 60)
print("Pydantic 사용자 데이터 검증 결과")
print("=" * 60)
print(f"전체 데이터 : {len(rows):>3}건")
print(f"유효 데이터 : {len(valid):>3}건")
print(f"오염 데이터 : {len(invalid):>3}건")


# 탈락 사유 출력
print()
print("[ 검증 실패 상세 ]")
print("-" * 60)
print(f"{'행':<6}{'필드':<20}{'사유'}")
print("-" * 60)

for item in invalid:
    for error in item["errors"]:
        field = ".".join(str(location) for location in error["loc"])

        print(f"{item['index']:<6}{field:<20}{error['msg']}")


# 첫 번째 유효 데이터 확인
if valid:
    print()
    print("[ 첫 번째 유효 데이터 ]")
    print("-" * 60)
    print(valid[0].model_dump_json(indent=2))

print("=" * 60)
