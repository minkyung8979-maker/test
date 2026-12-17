# 문제 1 상품 목록 — 원인 분석 결과

코드는 고치지 않았다. 요청 주소 → 뷰 → 템플릿 → 모델 순서로 읽었다. 요약은 `harness/CONTRACT-1.md` 「문제 기록」 · 「영향 범위」에 있다.

## 0. 읽은 길

| 단계 | 파일:줄 | 읽은 것 |
|---|---|---|
| 요청 주소 | `catalog/urls.py:9` | `products/` → `views.product_list` |
| 뷰 | `catalog/views.py:27-40` | `Product.objects.filter(is_active=True).order_by("category__display_order", "name")` — 상품만 읽고 관련 데이터는 읽지 않는다. `?category=`이면 `get_object_or_404(Category)`(33) 1개. `category_nav()`(37)가 1개 |
| 템플릿 | `templates/catalog/product_list.html:5,17-28` | `{{ products\|length }}`(5)가 상품 쿼리를 한 번 실행해 결과를 쥐고, `{% for %}`(17)는 그 결과를 재사용한다. 한 줄마다 `product.category.name`(20), `ingredient_names`(23), `stock_total`(24), `rating_summary`(27, 두 번) |
| 모델 | `catalog/models.py:51-72` | 세 속성이 매번 DB를 새로 읽는다: `self.ingredients.order_by("name")`(54), `self.stocks.filter(...).aggregate(...)`(62), `self.reviews.filter(...).aggregate(...)`(68) |
| 쿼리가 없는 곳 | `bakery/settings.py:31` · `catalog/context_processors.py` | 세션이 서명한 쿠키라 DB를 읽지 않고, 컨텍스트 프로세서도 세션만 읽는다 |

## 1. 왜 느린지

원인: 상품 목록이 상품 한 줄마다 DB를 5번 따로 읽는다(N+1). 뷰가 종류 · 재료 · 재고 · 리뷰를 미리 읽어 오지 않아서, 템플릿이 줄을 그릴 때마다 모델이 새 쿼리를 낸다.

상품 한 줄이 내는 쿼리:

| 칸 | 코드 | 쿼리 |
|---|---|---|
| 종류 | `product.category.name` — 외래 키를 줄마다 따로 조회 (`product_list.html:20`) | 1개 |
| 주요 재료 | `ingredient_names` → `self.ingredients.order_by("name")` (`models.py:54`). `order_by`는 새 쿼리를 만든다 | 1개 |
| 재고 | `stock_total` → `self.stocks.filter(store__is_open=True).aggregate(...)` (`models.py:62`) | 1개 |
| 평균 별점 | `rating_summary` → `self.reviews.filter(...).aggregate(...)` (`models.py:68`). 템플릿이 `{% if %}`와 출력에서 두 번 부르고(`product_list.html:27`), 속성은 부를 때마다 다시 계산한다 | 2개 |
| 합계 | | 5개 |

쿼리 수 = 상품 수 × 5 + 고정(`products` 1 + `category_nav` 1 = 2, `?category=` 선택 시 + `get_object_or_404` 1 = 3).

| 화면 | 상품 수 | 읽은 대로 계산 | 측정(`harness/results/1/measure-repro.json`) | 맞나 |
|---|---|---|---|---|
| 케이크 `?category=cake` | 20 | 20×5+3 = 103 | 103 | 맞음 |
| 식빵·하드빵 `?category=bread` | 120 | 120×5+3 = 603 | 603 | 맞음 |
| 전체 `/products/` | 600 | 600×5+2 = 3,002 | 3,002 | 맞음 |

세 값이 정확히 맞아서 원인으로 본다. 시간은 쿼리 하나에 약 2ms(5,866.5ms ÷ 3,002개)로, 쿼리 수를 따라 125.6 → 844.3 → 5,866.5ms로 늘어난다.

## 2. 어떻게 고칠지 — 방법 두 가지

제약: 한 화면에 모두 보인다(제약 1, 페이지 나누기 불가), 결과를 저장해 두지 않는다(제약 2, 캐시 불가). 그래서 「쿼리를 줄이는」 방법만 남는다.

| | 방법 A (추천): 미리 읽고 모델 속성이 그 값을 쓴다 | 방법 B: 뷰가 줄마다 값을 계산해 템플릿에 넘긴다 |
|---|---|---|
| 방법 | `views.py`에서 `select_related("category")` + `prefetch_related("ingredients", "stocks__store", "reviews")`. `models.py`의 세 속성이 `.all()`로 미리 읽은 값을 쓰고, 휴업 매장 · 숨김 리뷰 거르기와 가나다순은 파이썬에서 한다 | 뷰가 미리 읽은 뒤 줄마다 재료 · 재고 · 별점 값을 계산한 딕셔너리를 만들어 넘기고, 템플릿이 그 이름으로 읽는다 |
| 바꾸는 파일 | `catalog/views.py` · `catalog/models.py` (2개) | `catalog/views.py` · `templates/catalog/product_list.html` (2개) |
| 화면에 보이는 값 | 템플릿이 그대로라 같다 | 템플릿 칸 연결을 바꾸므로 칸마다 다시 확인해야 한다 |
| R3 · R4 · R5 계산 | 모델 한 곳에만 있다 | 뷰에 새로 한 벌 생기고, 상품 상세는 모델의 옛 계산을 쓴다 — 두 벌이 어긋날 수 있다 |
| 쿼리 수 | 상품 수와 무관하게 6개(`products` 1 + 재료 1 + 재고 1 + 매장 1 + 리뷰 1 + `category_nav` 1), `?category=` 선택 시 7개 | 같은 수준 |
| 위험 | 속성이 미리 읽은 값이 없을 때(상품 상세)도 그대로 동작해야 한다 | 업무 규칙 계산이 뷰로 옮겨 가서 규칙 위치가 흩어진다 |

추천: 방법 A. 화면 쪽을 건드리지 않아 보이는 값이 그대로이고, 규칙 계산이 한 곳에 남는다. (파일 수는 둘 다 2개이지만 B는 화면 파일이 바뀐다.)

참고 — 데이터베이스에서 한 번에 합산하는 방법(`annotate`)도 있지만, 재고 · 리뷰 · 재료는 모두 한 상품에 여러 줄이라 한 쿼리에서 합치면 줄이 곱해져 합계가 틀어질 수 있다(R4 · R5 위험). 서브쿼리가 필요해 코드가 길어지므로 비교에서 뺐다.

방법 A에서 지킬 점(수정 단계 메모):
- 가나다순은 지금 DB 정렬(`order_by("name")`)과 같아야 한다. 파이썬 `sorted`가 같은 결과를 내는지 재료 이름 데이터로 확인한다.
- 별점 반올림은 `ROUND_HALF_UP` 그대로 둔다(`rules-1.md` 용어 · 참고).
- 상품 상세에서 `rating_summary`는 미리 읽지 않고도 같은 값을 내야 한다.
- 상품 상세에서 리뷰를 `aggregate` 대신 `.all()`로 읽게 되면, 리뷰가 아주 많은 상품에서 읽는 양이 는다. 작은 비용이지만 수정 때 확인한다(추측).

## 3. 고치면 어디까지 영향이 가는지

수정 파일: `catalog/views.py` · `catalog/models.py`

바꾸는 곳을 쓰는 곳(검색 결과):

| 바꿀 코드 | 쓰는 곳 | 비고 |
|---|---|---|
| `Product.ingredient_names` | `templates/catalog/product_list.html:23` 한 곳 | |
| `Product.stock_total` | `templates/catalog/product_list.html:24` 한 곳 | |
| `Product.rating_summary` | `templates/catalog/product_list.html:27`, `templates/catalog/product_detail.html:21` | 상품 상세가 함께 영향받는다 |
| `views.product_list` | `catalog/urls.py:9` 한 곳 | |
| `category_nav()` | `views.py:22`(홈), `views.py:37`(목록) | 바꾸지 않는다 |

영향을 받는 기능 (화면의 말로, `CONTRACT-1.md` 「영향 범위」 표와 같다):

| 기능 | 화면 | 지킬 기능 표 번호 | 체크리스트(`keep-1.md`)에 있나 |
|---|---|---|---|
| 판매 중인 상품만 보이고 종류 순서 · 상품명 가나다순으로 나열 | 상품 목록 | R1 · R2 | 아직 없음(예시 한 줄뿐) |
| 종류 칸에 종류 이름 | 상품 목록 | 새 기능 | 없음 |
| 주요 재료 3개까지 · 외 N개 | 상품 목록 | R3 | 없음 |
| 재고는 영업 매장만 더하고 0이면 품절 | 상품 목록 | R4 | 예시로 있음(★) |
| 평균 별점과 리뷰 수 · 리뷰 없음 | 상품 목록 | R5 | 없음 |
| 재고 · 리뷰를 바꾸면 다음 요청에 바로 보임 | 상품 목록 | R7 | 없음 |
| 리뷰 머리에 보이는 평균 별점 | 상품 상세 | 새 기능 | 없음 |

알림: 「종류 칸」과 「상품 상세의 별점」은 「지킬 기능」 표(R1~R7)에 없는 기능이다. 이번 수정이 건드리므로 이 둘도 테스트로 지켜야 한다. 상품 상세는 모델의 별점 계산을 함께 쓰기 때문에, 목록만 테스트하면 상세가 깨져도 놓친다.

영향이 없는 것(읽어서 확인):
- 목록의 회원가 칸 — `catalog/templatetags/member.py`가 가격과 등급만 쓴다(요청 2의 범위).
- 종류 필터의 상품 수 — `category_nav()`는 이미 쿼리 1개이고 바꾸지 않는다.
- 상품 상세의 재료 · 재고 · 리뷰 목록 — `shop_views.py:24-26`이 자기 쿼리를 직접 쓴다.
- 장바구니 · 주문 — `Product.objects.in_bulk`만 쓰고 세 속성을 쓰지 않는다(`shop_views.py:62,82`).
- 픽업 예약 화면 — `reservations/views.py:21`이 자기 쿼리를 쓰고 세 속성을 쓰지 않는다(요청 3의 범위).

## 4. 건드리지 않을 파일

`templates/catalog/product_list.html` · `templates/catalog/product_detail.html` · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/templatetags/bakery_format.py` · `catalog/context_processors.py` · `reservations/views.py` · `catalog/seeding.py` · `bakery/diagnostics.py` · `bakery/settings.py`

## 5. 직접 확인하지 못한 것

- 방법 A의 쿼리 수(6개 · 7개)는 코드에서 센 값이다. 고친 뒤 `check.py 1 --label after`로 확인한다.
- 숨김 리뷰만 있는 상품, 휴업 매장 재고만 있는 상품 같은 경계는 아직 데이터로 돌려 보지 않았다(추측이 아니라 미확인).
