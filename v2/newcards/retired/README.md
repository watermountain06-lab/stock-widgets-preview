# 내린 카드 (거래가 끝난 종목)

`python3 pipeline/retire_ticker.py T --date YYYY-MM-DD --reason "…"`가 여기로 옮긴다. 절차와 이유는 그 스크립트 머리말에 있다.
루트의 `{T}_full_widget.html`은 "거래 종료" 띠를 달고 남고(링크 유지), 목록은 `site_data/retired.json`이다.

| 카드 | 거래 종료 | 이유 |
|---|---|---|
| AES | 2026-12-02 | GIP·EQT 컨소시엄 인수 완료(주당 15달러 현금), NYSE 상장폐지 |
| TECH | 2026-12-02 | Merck KGaA 인수 완료(주당 73달러 현금), Nasdaq 상장폐지 |
