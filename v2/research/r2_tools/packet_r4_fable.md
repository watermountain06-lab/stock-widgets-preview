4라운드 — 비판만 한다(고친 안을 새로 쓰지 말 것). 3라운드 수정분만 본다. 과제: 수정이 지적을 해소했는지, 새 구멍. 필수/권장/사소, 숫자 반례, 한국어로 짧게. 앞 라운드 처리·범위 밖 항목과 이미 판정된 공통 사항은 다시 제기하지 않는다.
=== 3라운드 처리 ===
- (Codex 필수) 1분기 최신 공시일을 (start, end, _tag)로 → 구현.
- (Codex 필수) 같은 날 공시 둘이 같은 1분기에 다른 역산 값 → 적용하지 않고 기록(제안을 모은 뒤 한꺼번에 적용).
- (Codex 권장) 9개월·연간 오태깅 검사에 같은 태그 조건 → 구현.
- (Fable P1·P2·P3) 2% 문턱 아래 잔차·태그 전환·창 구간 불일치 → 한계로 두고 불변식 위반 목록(1%)으로 보고.
- (Fable P4) 더할 수 없는 항목 → 해당 없음: quarterly_flow 호출처는 모두 금액 항목(FLOW_TAGS·영업이익·순이익·감가상각·eps_oneoff의 손익 태그)이고 주식 수·EPS는 지나지 않는다(호출처 grep 확인).
- (Fable S1) 2분기 재실림 기록을 1분기 후보·태그 확인 뒤로 옮김. (S2 1분기 정정본이 옛 값을 다시 실음) → 드묾, 한계.
- (Fable S3) 시험 추가: T10에 전년 1분기 4,333 유지, T11 두 번째 재작성 4% → 4,300, T11b 1.1%(문턱 아래 — 안 바뀜, 한계 P1), T12 같은 날 충돌, T13 다른 태그 연간 값. 16개 모두 통과.
=== 수정 후 함수 전문 ===
def _restated_q1_from_h1(raw, rows):
    """R2(2026-11-29 사용자 결정 "재작성 종목 전체에 적용", 설계 dr 2라운드 — research/restated_q1_design.md): 재작성 종목의 1분기 3개월 값이
    재작성 전 공시에만 있고, 재작성 기준 1분기는 나중 공시의 반기 누계 안에만 있을 때 1분기 = 반기 − 2분기(같은 공시·같은 태그 짝).
    BDX: Q1 FY26 10-Q(2026-02-09)가 Waters 분사 전이라 매출 $5,252M — Q2 FY26 10-Q 반기 $9,200M − 2분기 $4,714M = $4,486M.
    발동 조건: ① 반기 h(160~200일)와 2분기 q2(80~100일, 끝이 같고 시작이 h 뒤 80~100일)가 같은 accn·같은 _tag이고 둘 다 그 기간의 최신 공시 값,
    ② 그 공시에 같은 기간·같은 _tag의 처음 공시 값과 2% 넘게 다른 비교 열(3개월·반기)이 하나 이상(재작성 증거 — 반올림 잡음 차단),
    ③ 1분기 행(같은 _tag)의 최신 공시가 그 공시보다 이르다, ④ 오태깅 검사: 반기 = 2분기(1분기 0과 구별 불가)이거나 반기 = 같은 공시·같은 시작일의
    9개월·연간 값이면 건너뜀(dr r2 — 부호·비율 검사는 분사로 손익 부호가 바뀌는 정상 재작성을 떨어뜨려 뺐다). 고친 값은 rows에 넣어 _bad_q·사다리·4분기 역산이 같은 값을 쓴다.
    공개일은 기존 1분기 그대로(RESTATED_LATEST 관례 — 나중 값 + 처음 공시일). 범위 밖: 3분기 분사(반기·2분기가 다시 안 실림), 누계만 공시하는 1분기, 16주 1분기."""
    tg = lambda e: e.get("_tag")
    first, last_filed = {}, {}
    for e in raw:
        k = (e["start"], e["end"], tg(e))
        if k not in first or e["filed"] < first[k]["filed"]:
            first[k] = e
        last_filed[k] = max(last_filed.get(k, ""), e["filed"])
    by_accn = {}
    for e in raw:
        if e.get("accn"):
            by_accn.setdefault(e["accn"], []).append(e)
    idx = {(e["start"], e["end"]): i for i, e in enumerate(rows)}
    out = list(rows)
    props = {}   # 1분기 (start, end) → [(accn, d)] — 같은 날 공시 둘이 다른 값을 내면 적용하지 않는다(dr r3)
    d_ = lambda a, b: (date.fromisoformat(b) - date.fromisoformat(a)).days
    for accn, grp in by_accn.items():
        fa = max(e["filed"] for e in grp)
        def _restated(e):
            f0 = first.get((e["start"], e["end"], tg(e)))
            return (f0 is not None and f0["filed"] < fa and f0.get("accn") != accn
                    and abs(e["val"] - f0["val"]) > 0.02 * max(abs(f0["val"]), 1))
        if not any((80 <= feh.days_between(e) <= 100 or 160 <= feh.days_between(e) <= 200) and _restated(e) for e in grp):
            continue   # 재작성 증거 없음(조용히 — 재작성 없는 공시가 대부분이라 기록하지 않는다)
        for h in grp:
            if not (160 <= feh.days_between(h) <= 200) or last_filed.get((h["start"], h["end"], tg(h))) != fa:
                continue
            for q2 in grp:
                if (q2["end"] != h["end"] or tg(q2) != tg(h) or not (80 <= feh.days_between(q2) <= 100)
                        or not (80 <= d_(h["start"], q2["start"]) <= 100)):
                    continue
                cand = [k for k in idx if k[0] == h["start"] and 0 <= d_(k[1], q2["start"]) <= 6 and 80 <= d_(k[0], k[1]) <= 100]
                if len(cand) != 1:
                    _R2_SKIPPED.append((accn, h["start"], h["end"], f"1분기 후보 {len(cand)}개"))
                    continue
                q1 = out[idx[cand[0]]]
                if tg(q1) != tg(h):
                    _R2_SKIPPED.append((accn, h["start"], q1["end"], "1분기 태그가 다름"))
                    continue
                if last_filed.get((q1["start"], q1["end"], tg(q1)), "") >= fa:
                    continue   # 이 공시(또는 뒤 공시)가 1분기 3개월 값을 직접 실었다 — dedup 값이 이미 최신
                if last_filed.get((q2["start"], q2["end"], tg(q2))) != fa:
                    _R2_SKIPPED.append((accn, h["start"], q1["end"], "2분기가 나중 공시에 다시 실림"))
                    continue
                d = h["val"] - q2["val"]
                v = q1["val"]
                if h["val"] == q2["val"] or any(x["start"] == h["start"] and tg(x) == tg(h) and feh.days_between(x) > 200 and x["val"] == h["val"] for x in grp):
                    _R2_SKIPPED.append((accn, h["start"], q1["end"], f"오태깅 의심 반기 {h['val']} (기존 1분기 {v})"))
                    continue
                props.setdefault(cand[0], []).append((accn, d))
    for k, ps in props.items():
        if len({d for _, d in ps}) > 1:
            _R2_SKIPPED.append((",".join(a for a, _ in ps), k[0], k[1], f"같은 날 공시들의 역산 값이 다름 {sorted({d for _, d in ps})}"))
            continue
        q1 = out[idx[k]]
        d = ps[0][1]
        if abs(d - q1["val"]) > 1e-9 * max(abs(q1["val"]), 1):
            out[idx[k]] = {**q1, "val": d, "_r2": ps[0][0]}
    return out


_R2_SKIPPED = []   # 재작성 증거가 있는 공시에서 짝을 찾았지만 적용하지 않은 후보(accn, 시작, 끝, 이유) — 검증 보고용


