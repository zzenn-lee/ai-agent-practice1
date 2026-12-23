# 원인 분석 2 — 골드 회원 금액이 화면마다 다르다

코드는 고치지 않았다. 줄 번호는 분석 시점(`baseline-2` 태그 전) 기준이다.

## 요청이 지나가는 길

| 화면 | 주소 → 뷰 | 골드 금액을 만드는 곳 | 화면에 적는 곳 |
|---|---|---|---|
| 목록 | `catalog/urls.py:9` → `views.py:27` | `templatetags/member.py:14-18` (설정을 읽고 10원 미만 버림) | `product_list.html:22` |
| 상세 | `urls.py:10` → `shop_views.py:14` | `shop_views.py:17-19` (설정을 읽고 10원 미만 버림, 목록과 같은 식을 한 번 더 적음) | `product_detail.html:9` |
| 장바구니 | `urls.py:12` → `shop_views.py:59` | `shop_views.py:68-70` (`0.9` 직접, **반올림**) | `cart.html:13,15,20` |
| 주문 | `urls.py:15` → `shop_views.py:78` | `shop_views.py:91-92` (`0.9` 직접, 버림) | 저장한 값을 `order_complete.html:12,14,19`가 그대로 표시 |
| 헤더 배너 | `base.html:57` (모든 화면) | 계산 없음 | `header_extra.html:11` (`10%` 직접) |

등급은 세션(`shop_views.py:31-37`)에 있고, `context_processors.py:6-13`이 모든 화면에 등급을 넘긴다. 할인율은 넘기지 않는다. 설정은 `bakery/settings.py:69`다.

## 1. 원인

골드 회원가를 구하는 코드가 네 곳에 따로 있고 배너 문구는 다섯 번째로 따로 적혀 있다. 그중 설정을 읽는 곳은 목록과 상세 두 곳뿐이다.

| 화면 | 틀린 점 |
|---|---|
| 장바구니 | `0.9`를 직접 적었고, 10원 단위를 버리지 않고 `ROUND_HALF_UP`으로 반올림한다 |
| 주문 | `0.9`를 직접 적었다. 지금 값은 맞지만 설정을 바꾸면 따라가지 않는다 |
| 배너 | `10%`를 직접 적었다. 지금 값은 맞지만 설정을 바꾸면 따라가지 않는다 |

### 계산과 측정 비교 (호두 깜빠뉴 4,350원 2개, 골드)

측정: `harness/measure.py 2 --label analysis` → `harness/results/2/measure-analysis.json`

| 화면 | 코드대로 계산 | 측정 (10%) | 15%로 덮어쓴 계산 | 측정 (15%) |
|---|---|---|---|---|
| 목록 · 상세 | 4350×90//100=3915 → 3,910 | 3,910 | 3697 → 3,690 | 따라감 |
| 장바구니 | 3915.0을 10원 단위 반올림 → 3,920, ×2=7,840 | 3,920 / 7,840 | 그대로 3,920 | 3,920 |
| 주문 | int(3915.0)//10×10=3,910, ×2=7,820 | 7,820 | 그대로 3,910 | 3,910 |
| 배너 | 고정 문구 | 골드 회원 10% 할인 | 고정 문구 | 골드 회원 10% 할인 |

모두 일치한다. 설정 참조 2곳, 하드코딩 3곳(`shop_views.py:70` · `shop_views.py:92` · `header_extra.html:11`)도 측정과 코드가 같다.

장바구니와 주문 금액은 모든 상품에서 다른 것이 아니다. 10% 할인값의 일의 자리가 5 이상인 정가(4,350 → 3,915)에서만 어긋난다. 5,000원 → 4,500원 같은 정가는 지금도 같다.

### 지금 코드로 15%를 적용하려면 고칠 곳: 4곳 (파일 3개)

| 순서 | 위치 | 고칠 내용 | 안 고치면 |
|---|---|---|---|
| 1 | `bakery/settings.py:69` | `gold` 값을 15로(운영팀이 바꾼다, 제약 3) | 목록 · 상세도 10% 그대로 |
| 2 | `catalog/shop_views.py:70` | `0.9`를 `0.85`로, **반올림도 버림으로** | 장바구니 3,920원 |
| 3 | `catalog/shop_views.py:92` | `0.9`를 `0.85`로 | 주문 3,910원 |
| 4 | `templates/partials/header_extra.html:11` | `10%`를 `15%`로 | 배너가 10% |

2번에서 숫자만 `0.85`로 바꾸면 4,350 × 0.85 = 3,697.5가 반올림되어 3,700원이 된다. 상세의 3,690원과 여전히 다르다.

이 밖에 `shop_views.py:69`와 `:92`의 주석에 `10%`가 남는다(동작에는 영향 없음). `shop_views.py:17`과 `member.py:16`은 설정을 읽으므로 고치지 않아도 따라간다.

## 2. 어떻게 고치나

| | 방법 1: `member.py`를 계산하는 한 곳으로(추천) | 방법 2: `catalog/pricing.py`를 새로 만들기 |
|---|---|---|
| 내용 | `templatetags/member.py`에 할인율을 읽는 함수(필터로도 등록) 하나를 두고 `member_price`가 그것을 쓴다. `shop_views.py`의 세 곳은 `member_price`를 부른다. 배너는 `header_extra.html`에서 그 필터로 할인율을 적는다 | 할인율 · 회원가 함수를 `pricing.py`로 옮기고 필터 · 뷰 · context processor가 가져다 쓴다 |
| 바꾸는 파일 | `catalog/templatetags/member.py` · `catalog/shop_views.py` · `templates/partials/header_extra.html` (3개) | 위 3개 + `catalog/pricing.py` · `catalog/context_processors.py` (배너 값을 context로 넘길 때, 5개) |
| 화면 값 | 다섯 화면 모두 P1~P4대로 | 같다 |
| 설정 참조 · 하드코딩 | 1곳 · 0곳 | 1곳 · 0곳 |
| 약점 | 계산 규칙이 템플릿 필터 모듈에 있고 뷰가 그 모듈을 가져다 쓴다 | 파일이 더 많이 바뀐다. 구조는 더 깔끔하다 |

방법 1을 추천한다. 업무 규칙대로 보이면서 바꾸는 파일이 적다. 두 방법의 값은 아직 고쳐서 잰 것이 아니라 코드로 계산한 예상이다.

고칠 때 지킬 것:

- P1: 일반 등급은 `member_price`를 거치더라도 정가를 그대로 돌려줘야 한다. 지금 식은 할인율 0%여도 10원 미만을 버린다(정가 4,355원 → 4,350원). 지금 장바구니 · 주문은 일반 등급을 따로 분기해서(`shop_views.py:71-72, 93-94`) 정가가 나온다. 함수 하나로 합칠 때 이 분기를 잃으면 안 된다.
- P2: 정수 계산(`price * (100 - rate) // 100`) 뒤 10원 미만을 버린다. 실수 곱셈과 반올림은 쓰지 않는다.
- 제약 2: 새 주석 · 문구에도 `10%`, `0.9`를 적지 않는다.
- 제약 3: `bakery/settings.py`는 고치지 않는다.
- 제약 4: 금액 형식(`won`)과 화면 구성은 그대로 둔다.
- 이미 저장한 주문의 단가 · 금액은 바뀌지 않는다(완료 화면은 저장값을 보여 준다).

## 3. 영향 범위

- 수정 파일: `catalog/templatetags/member.py`, `catalog/shop_views.py`, `templates/partials/header_extra.html`
- 건드리지 않을 파일: `bakery/settings.py`, `catalog/context_processors.py`, `catalog/views.py`, `catalog/models.py`, `catalog/urls.py`, `catalog/templatetags/bakery_format.py`, `templates/catalog/`, `templates/base.html`, `templates/reservations/`, `reservations/`
- 함께 영향받는 화면: `header_extra.html`은 `base.html:57`이 넣으므로 홈 · 상품 목록 · 상세 · 장바구니 · 주문 완료 · 픽업 예약(`reservations/new.html`, `done.html`)의 머리글이 모두 영향을 받는다. 배너와 등급 선택이 같은 파일에 있다. `member_price` 필터를 쓰는 템플릿은 `product_list.html:22` 하나다.

| 바꿀 코드 | 영향받는 기능 |
|---|---|
| `member.py:member_price` · 할인율 함수 | 목록의 골드 회원가(P2), 일반 등급의 정가 표시(P1) |
| `shop_views.py:product_detail` | 상세의 골드 회원가(P2), 일반 등급에는 회원가 칸 없음(P1) |
| `shop_views.py:cart_view` | 장바구니 단가 · 줄 금액 · 합계(P1, P2, P3) |
| `shop_views.py:order_create` | 주문 완료의 단가 · 줄 금액 · 주문 금액과 저장한 주문(P1, P2, P3) |
| `header_extra.html` | 골드 배너의 할인율(P4), 일반 등급에는 배너 없음(새 기능), 머리글의 등급 선택(새 기능) |

## 지킬 기능 체크리스트에 없는 것

`notes/keep-2.md`에는 지금 P1 한 줄만 있다. 다음이 없다.

- 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다(P2)
- 줄 금액은 단가 × 수량, 합계는 줄 금액의 합이다(P3)
- 배너의 할인율은 실제 적용하는 할인율과 같다(P4)
- 일반 등급에는 골드 배너가 보이지 않는다(새 기능)
- 머리글에서 등급을 바꾸면 화면의 금액과 배너가 따라 바뀐다(새 기능)

`keep-2.md`는 기능 ID를 `notes/FEATURE_MAP.md`에서 가져온다고 적었지만 그 파일은 지금 없다.
