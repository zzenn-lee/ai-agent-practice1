# 문제 3 원인 분석

## 따라간 길
`/reservations/new/` → `reservations/urls.py` → `reservations/views.py:reservation_new`(입력 해석 → 규칙 판단 → 저장·알림). `status.py`는 표시만 하고 판단에 쓰지 않는다.

## 원인과 결과 비교
| 증상 | 원인 | 계산 |
|---|---|---|
| 월요일 접수 | `int(pickup_date.strftime("%w")) == closed_weekday` | 월요일 `%w`=1, 설정 0 → 통과 |
| 일요일 거절 | 같은 줄 | 일요일 `%w`=0 = 설정 0 → 「월요일 휴무」 |
| 한도 초과 접수 | 합계를 `pickup_at=pickup_at`로 거른다 | 11:00의 10개가 12:00 합계에서 빠져 0+3≤12 |

두 원인은 서로 다르다.

## 방법 비교
| 방법 | 바꾸는 파일 | 약점 |
|---|---|---|
| A. 뷰에서 `weekday()`와 `pickup_at__date` 사용(추천) | `reservations/views.py` | 판단이 뷰에 남는다 |
| B. 규칙 판단을 새 모듈로 분리 | 뷰 + 새 파일 | 이번 요청보다 범위가 크다 |

## 영향 범위
`harness/CONTRACT-3.md` 「영향 범위」 표.
