# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

담당 서브에이전트(analyze-cause)의 분석 메모를 메인 대화가 옮겨 적었다. 코드는 고치지 않았다. 추천안 요약은 `harness/CONTRACT-2.md` 「문제 기록」 · 「원인 분석 추천안」에 있다.

## 1. 읽은 길
- 요청 주소: `catalog/urls.py:9-16`
  - 목록 `/products/` → `catalog/views.py:27 product_list` → `templates/catalog/product_list.html:22` → 필터 `catalog/templatetags/member.py:member_price`
  - 상세 `/products/<slug>/` → `catalog/shop_views.py:14 product_detail`(17-19에서 직접 계산) → `product_detail.html:9`
  - 장바구니 `/cart/` → `shop_views.py:59 cart_view`(68-72에서 직접 계산) → `cart.html:13 · 15 · 20`
  - 주문 `/order/` → `shop_views.py:78 order_create`(91-94에서 직접 계산) → 저장 → `/order/<번호>/` → `shop_views.py:104 order_complete` → `order_complete.html:12 · 14 · 19`
  - 배너 → `bakery/settings.py:43`의 컨텍스트 프로세서 `catalog/context_processors.py:6 member` → `templates/base.html:57`이 `partials/header_extra.html` 포함 → `header_extra.html:11`의 「골드 회원 10% 할인」 글자 직접 기재
- 숫자에 끼어드는 다른 곳: `bakery/settings.py:69`의 `MEMBER_DISCOUNT_RATES = {"basic": 0, "gold": 10}`뿐이다. 미들웨어 · 모델 속성은 금액에 관여하지 않는다(`Product.price`는 정수 필드, seed 4,350). 템플릿은 받은 값을 `won`으로 찍기만 한다.

## 2. 계산표 (골드, 호두 깜빠뉴 4,350원 × 2개)

| 화면 | 코드 | 계산 | 계산 값 | 측정 값 | 일치 |
|---|---|---|---|---|---|
| 목록 회원가 | `member.py:16-18` | 4350×90//100 = 3915 → 3915 − 3915%10 | 3,910 | 3,910 | O |
| 상세 회원가 | `shop_views.py:17-19` | 위와 같은 식 | 3,910 | 3,910 | O |
| 장바구니 단가 | `shop_views.py:70` | 4350*0.9 = 3915.0 → `Decimal(3915.0).quantize(1E1, HALF_UP)` | 3,920 | 3,920 | O |
| 장바구니 합계 | `shop_views.py:73-74` | 3,920 × 2 | 7,840 | 7,840 | O |
| 주문 단가/금액 | `shop_views.py:92` | `int(3915.0)//10*10` = 3,910 → ×2 | 7,820 | 7,820 | O |
| 배너 | `header_extra.html:11` | 직접 적힌 글자 | 「골드 회원 10% 할인」 | 같음 | O |

- 읽기 전용 한 줄 계산 출력: `3915.0 3920 3910`.
- 후보 「부동소수점 오차」는 4350*0.9가 정확히 3915.0이라 버렸다. 「반올림 vs 버림」만 3,910/3,920 차이를 설명한다.
- 15%에서 장바구니 · 주문 · 배너가 따라가지 않는 것은 `0.9`(`shop_views.py:70`, `:92`)와 「10%」(`header_extra.html:11`) 직접 기재로 설명된다.

## 3. 원인
- 골드 회원가 계산이 네 곳(`shop_views.py:17-19` · `:70` · `:92`, `member.py:16-18`)에 복사되어 있다.
- 장바구니만 10원 단위로 반올림해 단가가 다르다(3,920 ≠ 3,910).
- 장바구니 · 주문 · 배너는 설정을 읽지 않는다.

## 4. 방법 비교

| 항목 | 방법 1 (추천) | 방법 2 | 방법 3 (제외) |
|---|---|---|---|
| 방법 | `member.py`의 `member_price`를 유일한 계산 지점으로 쓰고 `discount_rate(tier)`를 더한다. 뷰 3곳은 이 함수를 부르고, 배너 비율은 컨텍스트 프로세서로 넘긴다 | `catalog/pricing.py`를 새로 만들어 계산 · 설정 읽기를 옮긴다. 뷰 · 필터 · 컨텍스트 프로세서가 이를 부른다 | 각 뷰의 `0.9`를 `settings` 값으로만 바꾼다 |
| 바꾸는 파일 | `member.py` · `shop_views.py` · `context_processors.py` · `header_extra.html` (4) | `pricing.py`(신규) + 위 4개 (5) | `shop_views.py` · `header_extra.html` (2) |
| 화면에 보이는 값 | 그대로(3,910 통일) | 그대로 | 그대로 |
| 규칙 계산 위치 | 템플릿태그 모듈 한 곳 | 별도 모듈 한 곳 | 네 곳(그대로) |
| 위험 | 뷰가 템플릿태그 모듈을 import한다 | 파일 하나 더 | 제약 2(끝자리 규칙을 뷰에 적지 않기) 위반, 반올림/버림이 다시 어긋남 |
| 판단 | 파일 수가 적어 추천 | 대안 | 제약으로 제외 |

- 제약 3에 따라 `settings.py` 값은 바꾸지 않는 방법만 후보로 했다.
- 고칠 때 지킬 점
  - 버림 식을 쓴다. 반올림은 쓰지 않는다.
  - 정수 계산만 쓰고 `* 0.9`는 쓰지 않는다.
  - 일반 등급은 정가 그대로다(P1).
  - 배너 문구 형식과 일반 등급의 배너 없음을 유지한다.
  - 설정 참조는 `member.py` 한 곳, 하드코딩은 0곳이어야 한다(G2).
  - 주석에도 「10%」를 남기지 않는다. 검사 도구가 파이썬 주석은 제외하지만 템플릿은 줄 전체를 본다.

## 5. 할인율을 15%로 바꾸려면 지금 코드로 몇 곳인가
- 설정 값: `bakery/settings.py:69` 1곳(운영팀 몫, 제약 3).
- 코드를 고쳐야 따라가는 곳: **3곳**
  - `shop_views.py:70` 장바구니 `0.9`
  - `shop_views.py:92` 주문 `0.9`
  - `templates/partials/header_extra.html:11` 배너 「10%」
- 코드 밖 표시: 주석 `shop_views.py:69` · `:92`의 「10%」 두 곳은 동작에 영향이 없다.
- 이미 설정을 따라가는 곳: `shop_views.py:17`(상세)과 `member.py:16`(목록).
- 끝자리 규칙(버림/반올림)은 네 곳에 각각 있다(`shop_views.py:19` · `:70` · `:92`, `member.py:18`).
- 소스 점검: 설정을 읽는 곳 2개, 숫자 직접 기재 3곳이라 G2(1곳 / 0곳)는 지금 틀리다.

## 6. 범위와 영향
- 수정 파일: `catalog/templatetags/member.py` · `catalog/shop_views.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html`
- 실행 경로와 공유 자원
  - `member_price` 필터는 공용 자원이다. `product_list.html:22`가 쓰고, 상세 · 장바구니 · 주문이 호출하게 된다.
  - `context_processors.member`는 모든 화면에 적용된다(`settings.py:43`).
  - `header_extra.html`은 `base.html:57`로 모든 화면에 들어간다.
- 건드리지 않을 파일: `bakery/settings.py`(제약 3) · `catalog/models.py` · `catalog/views.py`(목록 뷰는 계산하지 않고 필터를 부를 뿐) · `catalog/urls.py` · 템플릿 `cart.html` · `product_list.html` · `product_detail.html` · `order_complete.html` · `base.html`(받은 값을 `won`으로 찍기만 함, 제약 4) · `catalog/templatetags/bakery_format.py` · `catalog/seeding.py` · `bakery/diagnostics.py` · `harness/` · `docs/` · `catalog/tests/`
- 함께 영향받는 화면: 목록 회원가 · 상세 회원가 · 장바구니(단가 · 줄 금액 · 합계) · 주문 완료(금액) · 모든 화면의 머리글 배너.
- 지킬 기능 후보: 일반 등급 정가(P1), 골드 회원가 계산(P2), 줄 금액 · 합계(P3), 배너 할인율(P4), 주문 저장 금액(P2 · P3에 묶는다).
- `notes/keep-2.md`에는 정가 한 줄만 있어, P2 · P3 · P4도 체크리스트에 더하고 테스트로 지켜야 한다.

## 7. 직접 확인하지 못한 것
- 서버를 띄워 화면에서 본 값은 없다. 재현 표의 측정값과 코드 계산, 읽기 전용 한 줄 출력으로 대조했다.
- `check.py 2`는 돌리지 않았다(추측: G2 실패, C1 · G1 실패 예상).
- `product_list.html`의 `{% load %}` 줄은 읽지 않았다(추측: 필터를 쓰므로 로드되어 있다).
- 방법 1에서 컨텍스트 프로세서가 `member.py`를 import할 때 순환이 없는지 코드로 보지 않았다(추측: `member.py`는 `django.conf`만 import해 문제 없다).
