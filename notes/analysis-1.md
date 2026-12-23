# 원인 분석 1 — 상품 목록이 느리다

코드는 고치지 않았다. 아래 줄 번호는 분석 시점(태그 전, 시작 상태) 기준이다.

## 요청이 지나가는 길

| 순서 | 위치 | 하는 일 |
|---|---|---|
| 주소 | `catalog/urls.py:9` | `/products/` → `views.product_list` |
| 뷰 | `catalog/views.py:27-40` | 판매 중 상품을 종류 순서 · 이름순으로 가져온다(29줄). 연관 데이터는 미리 읽지 않는다 |
| 템플릿 | `templates/catalog/product_list.html:17-28` | 상품마다 한 줄씩 그리며 종류 · 재료 · 재고 · 별점을 읽는다 |
| 모델 | `catalog/models.py:52-72` | 재료 · 재고 · 별점 속성이 부를 때마다 쿼리를 새로 보낸다 |

## 1. 왜 느린가

상품 한 줄을 그릴 때 쿼리가 5번 나간다(N+1 쿼리).

| 화면 칸 | 템플릿 줄 | 쿼리를 보내는 코드 | 상품당 |
|---|---|---|---|
| 종류 | 20 `product.category.name` | FK를 그때 읽는다(`models.py:43`, 뷰에 `select_related` 없음) | 1 |
| 주요 재료 | 23 `product.ingredient_names` | `models.py:54` `self.ingredients.order_by("name")` | 1 |
| 재고 | 24 `product.stock_total` | `models.py:62` `filter(...).aggregate(...)` | 1 |
| 평균 별점 | 27 `product.rating_summary` | `models.py:68` `filter(...).aggregate(...)`. 템플릿이 **두 번** 부른다(class 판단, 값 표시) | 2 |

목록 밖의 고정 쿼리는 상품 목록 1번(`views.py:29`), 종류 필터 1번(`views.py:9-13`)이고, 종류를 고르면 종류 조회 1번(`views.py:33`)이 더 붙는다. 세션은 서명 쿠키라 DB를 읽지 않는다(`bakery/settings.py:31`).

### 계산과 측정 비교

| 화면 | 계산 | 측정 |
|---|---|---|
| 케이크 | 5 × 20 + 3 = 103 | 103 |
| 식빵·하드빵 | 5 × 120 + 3 = 603 | 603 |
| 전체 | 5 × 600 + 2 = 3,002 | 3,002 |

켜 둔 서버의 `/products/?category=cake&sql=1` 패턴도 같다: 리뷰 합계 40개, 종류 20개, 재료 20개, 재고 20개, 고정 3개.

시간이 상품 수를 따라 느는 주된 까닭을 이 쿼리 수로 본다(추측: 쿼리를 줄인 뒤 다시 재야 확인된다).

## 2. 어떻게 고치나

| | 방법 1: 미리 읽기(추천) | 방법 2: DB에서 합계를 붙여 오기 |
|---|---|---|
| 내용 | 뷰에서 `select_related("category")`와 `prefetch_related`(재료 · 재고+매장 · 리뷰). 모델 속성은 `.all()`로 읽어 파이썬에서 거르고 더한다 | 뷰에서 `annotate` + `Subquery`로 재고 합 · 별점 합 · 리뷰 수를 붙인다. 재료는 따로 미리 읽는다 |
| 바꾸는 파일 | `catalog/views.py` · `catalog/models.py` (2개) | `catalog/views.py` · `catalog/models.py` 또는 `product_list.html` (2개 이상) |
| 화면 값 | 지금의 규칙 코드(반올림, 「외 N개」)를 그대로 쓴다 | 속성과 화면에 계산 경로가 둘이 되기 쉽다 |
| 쿼리 수(계산) | 전체 5번, 종류 선택 6번 | 비슷하거나 더 적다 |
| 약점 | 리뷰 행을 모두 메모리에 올린다 | 코드가 길고, 합계를 조인으로 섞으면 값이 부풀 수 있다 |

방법 1을 추천한다. 파일 2개로 끝나고 R3~R5의 계산식이 한 곳에 남는다. 두 방법 모두 파일 1개로는 안 된다. 속성이 `order_by` · `filter` · `aggregate`를 쓰고 있어 뷰에서 미리 읽어도 무시하고 새 쿼리를 보내기 때문이다. 템플릿은 별점을 두 번 부르지만, 미리 읽으면 쿼리가 나가지 않아 고치지 않아도 된다.

지킬 것:

- R3: 재료 정렬은 파이썬 `sorted`로 한다. 지금 SQLite 기본 정렬과 순서가 같다.
- R4 · R5: 휴업 매장 재고와 숨김 리뷰를 파이썬에서 빠뜨리지 않고 거른다. 반올림은 `ROUND_HALF_UP`을 그대로 둔다.
- 제약 1 · 2: 페이지를 나누지 않고 캐시도 쓰지 않는다. `prefetch_related`는 요청마다 새로 읽는다.

한계: 쿼리 수는 상품 수와 무관해지지만 600줄을 만들고 그리는 시간은 남는다. 완료 조건 「여는 시간이 함께 늘지 않는다」를 글자 그대로 만족하기는 어렵고, 고친 뒤 시간을 재서 판단해야 한다.

## 3. 영향 범위

- 수정 파일: `catalog/views.py`, `catalog/models.py`
- 건드리지 않을 파일: `templates/`, `catalog/shop_views.py`, `catalog/templatetags/`, `catalog/context_processors.py`, `catalog/urls.py`, `catalog/seeding.py`, `bakery/`, `reservations/`
- 함께 영향받는 화면: 상품 상세 `/products/<slug>/`의 리뷰 제목 옆 별점(`product_detail.html:21`이 `rating_summary`를 쓴다). `ingredient_names` · `stock_total`을 쓰는 곳은 목록뿐이고, 상세의 재료 · 재고는 `shop_views.py`가 따로 읽는다.

| 바꿀 코드 | 영향받는 기능 |
|---|---|
| `views.py:product_list` | 목록에 나오는 상품(R1), 순서(R2), 상세 링크(R6), 종류 칸, 상품 수 표시, 종류 선택, 골드 회원가 칸, 다음 요청에 바로 반영(R7) |
| `models.py:ingredient_names` | 목록의 주요 재료(R3) |
| `models.py:stock_total` | 목록의 재고 · 품절(R4, R7) |
| `models.py:rating_summary` | 목록의 별점(R5, R7), 상세의 별점 |

## 지킬 기능 체크리스트에 없는 것

`notes/keep-1.md`에는 지금 「품절」 한 줄만 있다. 다음은 아직 없다.

- 판매 중인 상품만 보인다(R1)
- 종류 순서 · 가나다순(R2)
- 주요 재료 3개와 「외 N개」(R3)
- 휴업 매장 재고는 빼고 더한다(R4의 나머지)
- 숨김 리뷰를 뺀 별점, 「리뷰 없음」(R5)
- 상품명을 누르면 상세로 간다(R6)
- 재고 · 리뷰 변경이 바로 보인다(R7)
- 상품 상세의 별점
- 종류 선택과 상품 수 표시, 종류 칸
- 골드 회원가 칸
