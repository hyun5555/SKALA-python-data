import polars as pl
from pathlib import Path
"""
customer_id,gender,senior,tenure_months,
monthly_charges,total_charges,contract,
payment_method,num_services,churn
"""
# EDA — 데이터에 뭐가 있는지부터
PROJECT_DIR = Path(__file__).resolve().parent
df = pl.read_csv(PROJECT_DIR.parent / 'data' / 'telco_churn.csv')
print(df.shape)
print(df.columns)
print(df.head())
print(df.describe())

print(df.group_by('churn').len())

# 이탈 그룹 vs 잔류 그룹 비교 (가설 세우기)
print(df.group_by('churn').agg([
    pl.col('monthly_charges').mean().alias('평균 요금'),
    pl.col('tenure_months').mean().alias('평균 가입 기간'),
    pl.len().alias('인원'),
]))


# Plotly 로 시각화 → HTML 리포트
import plotly.express as px

pdf = df.to_pandas()
fig = px.box(pdf, x = 'churn', y = 'monthly_charges', title = '이탈 여부 별 월 요금 분포')
output_dir = PROJECT_DIR / 'output'
output_dir.mkdir(parents=True, exist_ok=True)
fig.write_html(output_dir / 'churn_charges.html')

from scipy import stats
churn_yes = pdf.loc[pdf['churn'] == 1, 'monthly_charges'].dropna()
churn_no = pdf.loc[pdf['churn'] == 0, 'monthly_charges'].dropna()
t, p = stats.ttest_ind(churn_yes, churn_no, equal_var=False)
print(f't-검정 p = {p:.2e}')

# 가공 — 결측 처리 · 인코딩
"""
 머신러닝 모델은 숫자만 이해합니다. `'Month-to-month'` 같은 글자는 못 읽습니다. 
 그래서 숫자로 바꿔줘야 하는데, 여기엔 함정이 있습니다.
# ❌ 위험한 인코딩: Month-to-month=0, One year=1, Two year=2
#    → 모델이 '2년 계약은 1년 계약의 2배다' 라고 오해합니다!
 
# ✅ One-Hot 인코딩: 각 범주를 독립된 0/1 컬럼으로
#    Contract_Month  Contract_One  Contract_Two
#         1               0             0
#         0               1             0
#    → 순서/크기 관계가 생기지 않습니다

"""

# ColumnTransformer — 컬럼마다 다른 전처리
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.impute import SimpleImputer

num_cols = ['tenure_months', 'monthly_charges', 'total_charges']
cat_cols = ['contract', 'payment_method', 'num_services']

preprocessor = ColumnTransformer([
    ('num', Pipeline([
        ('imp', SimpleImputer(strategy='median')),
        ('sc', StandardScaler()),
    ]), num_cols),
    ('cat', OneHotEncoder(handle_unknown = 'ignore'), cat_cols)
])
# handle_unknown='ignore' : 실전에서 못 보던 범주가 와도 안 터짐

# 모델 학습 — Pipeline 으로 묶어서
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

X = pdf.drop(columns=['churn'])
y = pdf['churn'].astype(int)

if y.nunique() != 2:
    raise ValueError(f'churn에는 0과 1 두 클래스가 필요합니다: {sorted(y.unique())}')

X_tr, X_te, y_tr, y_te = train_test_split(
    X, y, test_size = 0.2, random_state = 42, stratify = y)

pipe = Pipeline([
    ('prep', preprocessor),
    ('model', RandomForestClassifier(n_estimators=200, random_state=42)),
])
pipe.fit(X_tr, y_tr)     # ★ 전처리+모델이 한 번에 학습 (누수 없음)


# 평가 — 왜 정확도가 아니라 ROC-AUC 인가
from sklearn.metrics import roc_auc_score, classification_report
import joblib
 
proba = pipe.predict_proba(X_te)[:, 1]     # ★ 확률을 씁니다 (0/1 아님)
auc = roc_auc_score(y_te, proba)
print(f'ROC-AUC = {auc:.3f}')              # ≈ 0.66
print(classification_report(y_te, pipe.predict(X_te)))
 
joblib.dump(pipe, output_dir / 'churn_model.joblib')   # ★ 전처리까지 통째로 저장
# 나중에: pipe = joblib.load('output/churn_model.joblib')
# pipe.predict(새데이터)   ← 전처리가 같이 딸려오므로 바로 예측 가능
