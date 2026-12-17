# 기능 · 코드 · 테스트 매핑

기능 하나가 어느 코드에서 실행되고 어느 테스트가 지키는지 잇는 표다. 파일을 고칠 때 바뀐 파일을 「코드」 칸에서 찾아, 그 기능의 테스트만 먼저 돌리는 데 쓴다(규칙은 `CLAUDE.md` 「공통 규칙」). 담당 서브에이전트는 이 파일을 직접 쓰지 않는다. 담당의 보고를 받아 메인 대화가 한 번에 고친다.

## 읽는 법

| 열 | 뜻 |
|---|---|
| 기능 ID | `F-{DOMAIN}-{NNN}` — 「지킬 기능」 표 다음 「재현 테스트」 표 순서로 매긴 도메인별 일련번호 |
| 기능 | 검증 기준 표의 기능 이름 그대로 |
| 코드(파일:함수) | 그 기능이 실행하는 코드를 `경로:함수`로 적고 ` · `로 잇는다. 모든 화면이 실행하는 파일에는 `(공용)`을 붙인다 |
| 테스트(ID → 이름) | `T-… → test_이름`을 ` · `로 잇는다. 테스트가 아직 없으면 비운다 |
| 검증 기준 번호 | `CONTRACT-N 번호` 꼴. 검사 도구가 문제 번호를 읽는다 |

- 테스트 ID: `T-{DOMAIN}-{기능 NNN}-{TYPE}-{NNN}` — 뒤 NNN은 그 기능 · 그 TYPE 안에서 파일 순서로 매긴다. TYPE은 `FUNC` · `REG` · `INT` · `PERF`.
- 「공용」 = 모든 화면이 실행하는 파일이다. 공용 파일이 바뀌거나 매핑에 없는 파일이 바뀌면 테스트를 전부 돌린다.
- 지금은 문제 1 기능만 채웠다. 골드 회원가 칸 같은 문제 2 기능(PRICING)과 문제 3 기능(PICKUP)은 그 문제의 테스트를 만들 때 더한다.
- 문제 1 테스트는 베이스라인 커밋에 묶여 있어 주석에 ID를 붙이지 않았다. 이름이 실제로 있는지만 검사한다. 주석의 ID는 문제 2 · 3 테스트부터 붙인다.

## 매핑

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-001-FUNC-001 → test_r1_only_active_products_listed · T-CATALOG-001-FUNC-002 → test_r1_inactive_hidden_in_category_filter | CONTRACT-1 R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name | CONTRACT-1 R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | catalog/models.py:Product.ingredient_names (공용) · catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-003-FUNC-001 → test_r3_three_ingredients_all_shown · T-CATALOG-003-FUNC-002 → test_r3_four_ingredients_cut_with_count · T-CATALOG-003-FUNC-003 → test_r3_sorted_regardless_of_insertion_order · T-CATALOG-003-FUNC-004 → test_r3_ingredients_not_mixed_between_products | CONTRACT-1 R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | catalog/models.py:Product.stock_total (공용) · catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-004-FUNC-001 → test_r4_closed_store_not_counted · T-CATALOG-004-FUNC-002 → test_r4_zero_is_soldout_one_is_shown | CONTRACT-1 R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | catalog/models.py:Product.rating_summary (공용) · catalog/views.py:product_list · templates/catalog/product_list.html · templates/catalog/product_detail.html · catalog/shop_views.py:product_detail | T-CATALOG-005-FUNC-001 → test_r5_average_excludes_hidden · T-CATALOG-005-FUNC-002 → test_r5_rounding_boundary · T-CATALOG-005-FUNC-003 → test_r5_no_reviews_or_only_hidden · T-CATALOG-005-FUNC-004 → test_r5_single_review | CONTRACT-1 R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | catalog/urls.py (공용) · catalog/shop_views.py:product_detail · templates/catalog/product_list.html | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | CONTRACT-1 R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list · catalog/models.py:Product.stock_total (공용) · catalog/models.py:Product.rating_summary (공용) | T-CATALOG-007-FUNC-001 → test_r7_stock_change_visible_next_request · T-CATALOG-007-FUNC-002 → test_r7_review_change_visible_next_request | CONTRACT-1 R7 |
| F-CATALOG-008 | 상품 목록의 종류 칸에 종류 이름이 보인다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-008-FUNC-001 → test_c1_category_name_shown | CONTRACT-1 C1 |
| F-CATALOG-009 | 상품 상세의 별점도 목록과 같게 보인다 | catalog/models.py:Product.rating_summary (공용) · catalog/shop_views.py:product_detail · templates/catalog/product_detail.html | T-CATALOG-009-FUNC-001 → test_d1_detail_rating_same_as_list | CONTRACT-1 D1 |
| F-CATALOG-010 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | catalog/views.py:product_list · catalog/models.py:Product.ingredient_names (공용) · catalog/models.py:Product.stock_total (공용) · catalog/models.py:Product.rating_summary (공용) | T-CATALOG-010-REG-001 → test_g1_query_count_independent_of_product_count | CONTRACT-1 G1 |
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/templatetags/member.py:member_price (공용) · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/catalog/product_list.html · templates/catalog/product_detail.html · templates/catalog/cart.html · templates/catalog/order_complete.html | T-PRICING-001-FUNC-001 → test_p1_basic_sees_list_price_on_every_screen | CONTRACT-2 P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/templatetags/member.py:member_price (공용) · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · bakery/settings.py:MEMBER_DISCOUNT_RATES (공용) · templates/catalog/product_list.html · templates/catalog/product_detail.html · templates/catalog/cart.html · templates/catalog/order_complete.html | T-PRICING-002-FUNC-001 → test_p2_gold_price_cuts_rate_and_floors_to_ten | CONTRACT-2 P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/shop_views.py:order_complete · templates/catalog/cart.html · templates/catalog/order_complete.html | T-PRICING-003-FUNC-001 → test_p3_line_amount_and_order_total_by_gold_order | CONTRACT-2 P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | catalog/context_processors.py:member (공용) · templates/partials/header_extra.html (공용) · templates/base.html (공용) · bakery/settings.py:MEMBER_DISCOUNT_RATES (공용) · templates/reservations/new.html · templates/reservations/done.html | T-PRICING-004-FUNC-001 → test_p4_banner_rate_matches_applied_rate | CONTRACT-2 P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/templatetags/member.py:member_price (공용) · templates/catalog/cart.html · templates/catalog/product_detail.html | T-PRICING-005-REG-001 → test_c1_cart_unit_same_as_detail_price | CONTRACT-2 C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | catalog/templatetags/member.py:member_price · catalog/templatetags/member.py:discount_rate (공용) · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/context_processors.py:member (공용) · templates/partials/header_extra.html (공용) · bakery/settings.py:MEMBER_DISCOUNT_RATES (공용) · templates/reservations/new.html · templates/reservations/done.html | T-PRICING-006-REG-001 → test_g1_rate_setting_followed_by_five_screens | CONTRACT-2 G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | catalog/templatetags/member.py:member_price · catalog/templatetags/member.py:discount_rate (공용) · catalog/shop_views.py · catalog/context_processors.py:member (공용) · templates/partials/header_extra.html (공용) | T-PRICING-007-REG-001 → test_g2_rate_read_from_one_setting_without_literals | CONTRACT-2 G2 |
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new · reservations/models.py:Reservation · reservations/models.py:Notification | T-PICKUP-001-FUNC-001 → test_ok_accepted_saves_one_reservation_and_notification | CONTRACT-3 OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_hours_until_30_minutes_before_closing | CONTRACT-3 RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new | T-PICKUP-003-FUNC-001 → test_rp3_pickup_from_two_hours_after_now | CONTRACT-3 RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days | CONTRACT-3 RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | CONTRACT-3 RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new · reservations/models.py:DailyCapacity · reservations/models.py:Reservation | T-PICKUP-006-FUNC-001 → test_rp6_same_time_over_daily_limit_shows_remaining | CONTRACT-3 RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | reservations/views.py:reservation_new | T-PICKUP-007-FUNC-001 → test_prio_highest_priority_message_only | CONTRACT-3 PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting | T-PICKUP-008-REG-001 → test_c1_closed_weekday_rejected_other_days_accepted | CONTRACT-3 C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | reservations/views.py:reservation_new · reservations/models.py:DailyCapacity · reservations/models.py:Reservation | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_day_total_across_times | CONTRACT-3 C2 |
| F-PICKUP-010 | 예약 현황 표는 저장된 예약을 픽업 날짜 · 매장 · 상품별로 더해 보여 준다 | reservations/status.py:daily_status · templates/reservations/_status.html · reservations/views.py:reservation_new · reservations/models.py:Reservation | T-PICKUP-010-FUNC-001 → test_st_status_table_sums_reservations_by_date_store_product | CONTRACT-3 ST |

- 문제 2의 배너 코드(`header_extra.html` · `context_processors.py`)는 `base.html`을 확장하는 예약 접수 · 완료 화면에서도 실행된다. 그래서 F-PRICING-004 · 006의 코드 칸에 `templates/reservations/new.html` · `done.html`을 더했다. 문제 2를 고친 뒤에는 예약 화면 테스트도 돌린다.
- 「예약 현황」 표는 체크리스트에 없던 새 기능이라 3단계에서 CONTRACT-3 「지킬 기능」 표에 ST 줄로 더하고 F-PICKUP-010으로 이어 매겼다.
- `reservations/models.py`의 모델에는 `(공용)`을 붙이지 않았다. 예약 화면(접수 · 현황)만 쓰고 catalog 화면은 실행하지 않는다. 판단은 메인 대화가 했다.

## 공용 코드

모든 화면이 실행하는 파일이다. 이 중 하나가 바뀌면 테스트를 전부 돌린다.

- `templates/base.html`
- `templates/partials/*`
- `catalog/context_processors.py`
- `catalog/urls.py`
- `bakery/*.py` (`bakery/settings.py`의 `MEMBER_DISCOUNT_RATES` 포함)
- `catalog/templatetags/*`
- `catalog/models.py`

## 폐기한 ID

없음. (지운 ID는 다시 쓰지 않는다.)
