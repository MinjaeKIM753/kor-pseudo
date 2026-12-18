"""Build a labelled synthetic set and score the detectors on it.

python eval/synth.py            # prints the table
python eval/synth.py --n 2000   # more sentences

All values are random. Sentences come from templates in this file, so treat the
score as a regression check, not as a measure on real data.
"""

from __future__ import annotations

import argparse
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kor_pseudo import find  # noqa: E402

R = random.Random(7)
SUR = "김 이 박 최 정 강 조 윤 장 임 한 오 서 신 권 황 안 송 류 홍".split()
GIVEN = "민재 서연 지훈 하은 도윤 수아 예준 지우 시우 하린 주원 서윤 건우 채원 우진 유나 현우 지민 준서 다은".split()
TITLE = ["님", " 고객님", " 대리", " 과장님", "씨", " 환자", " 선생님", " 팀장"]
SIDO = ["서울특별시", "부산광역시", "경기도", "인천광역시", "대전광역시", "경상북도"]
GU = ["강남구", "해운대구", "성남시 분당구", "연수구", "유성구", "구미시"]
ROAD = ["테헤란로", "해운대로", "판교역로", "센트럴로", "대학로", "송정대로"]
BANK = ["국민은행", "신한은행", "농협", "카카오뱅크", "우리은행"]


def luhn_fill(prefix: str, n: int) -> str:
    body = prefix + "".join(R.choice("0123456789") for _ in range(n - len(prefix) - 1))
    for d in "0123456789":
        s = body + d
        tot, alt = 0, False
        for ch in reversed(s):
            x = int(ch)
            if alt:
                x = x * 2 - 9 if x > 4 else x * 2
            tot += x; alt = not alt
        if tot % 10 == 0:
            return s
    raise RuntimeError


def biz() -> str:
    while True:
        d = [R.randint(0, 9) for _ in range(9)]
        w = [1, 3, 7, 1, 3, 7, 1, 3, 5]
        s = sum(a * b for a, b in zip(d, w)) + (d[8] * 5) // 10
        c = (10 - s % 10) % 10
        x = "".join(map(str, d + [c]))
        return f"{x[:3]}-{x[3:5]}-{x[5:]}"


def val(kind: str) -> str:
    if kind == "이름":
        return R.choice(SUR) + R.choice(GIVEN)
    if kind == "주민번호":
        y, m, d = R.randint(50, 99), R.randint(1, 12), R.randint(1, 28)
        sep = R.choice(["-", "-", ""])
        return f"{y:02d}{m:02d}{d:02d}{sep}{R.choice('12')}{R.randint(0, 999999):06d}"
    if kind == "전화":
        mid = R.randint(1000, 9999)
        return R.choice([f"010-{mid}-{R.randint(1000, 9999)}", f"010{mid}{R.randint(1000, 9999)}",
                         f"02-{R.randint(100, 9999)}-{R.randint(1000, 9999)}", f"+82 10-{mid}-{R.randint(1000, 9999)}"])
    if kind == "이메일":
        return f"{R.choice(['mj', 'kim.sy', 'hello', 'dev_01'])}{R.randint(1, 99)}@{R.choice(['naver.com', 'gmail.com', 'company.co.kr'])}"
    if kind == "카드":
        c = luhn_fill(R.choice(["4", "5", "9"]), 16)
        return R.choice([" ".join(c[i:i + 4] for i in range(0, 16, 4)), "-".join(c[i:i + 4] for i in range(0, 16, 4))])
    if kind == "계좌":
        return f"{R.randint(100, 999999)}-{R.randint(10, 99)}-{R.randint(100000, 9999999)}"
    if kind == "주소":
        i = R.randrange(len(SIDO))
        return f"{SIDO[i]} {GU[i]} {ROAD[i]} {R.randint(1, 300)}" + R.choice(["", f", {R.randint(1, 20)}층", f" {R.randint(101, 120)}동 {R.randint(101, 1504)}호"])
    if kind == "사업자번호":
        return biz()
    raise KeyError(kind)


TEMPLATES = [
    ("{이름}{t} 주문 건 확인했습니다. 연락처는 {전화}입니다.", ["이름", "전화"]),
    ("성명: {이름}\n주민등록번호: {주민번호}\n주소: {주소}", ["이름", "주민번호", "주소"]),
    ("환불은 {bank} {계좌}로 부탁드립니다. 예금주 {이름}", ["계좌", "이름"]),
    ("결제 카드 {카드} 승인 취소 요청드립니다.", ["카드"]),
    ("견적서 보낼 메일은 {이메일}, 사업자번호는 {사업자번호} 입니다.", ["이메일", "사업자번호"]),
    ("배송지를 {주소}로 바꿔 주세요. 받는 분 {이름}, {전화}", ["주소", "이름", "전화"]),
    ("어제 {이름}{t}께서 {전화}로 문의 주셨어요.", ["이름", "전화"]),
]

NEGATIVES = [
    "주문번호 2026-1218-004512 확인 부탁드립니다.",
    "총 결제 금액은 1,234,500원이고 12월 18일 오후 3시에 배송됩니다.",
    "이번 주 금요일까지 박과장님께 보고 드리겠습니다.",
    "고객센터 운영 시간은 09:00-18:00입니다.",
    "버전 2.14.3에서 수정되었습니다. 이슈 #4821 참고.",
    "정말 감사합니다. 이상 문의 내용이었습니다.",
    "송장번호 6894-2231-0012 조회가 안 돼요.",
    "모델명 SM-S928N, 일련번호 R5CX12345678",
    "1588-0000은 대표번호라서 개인정보가 아닙니다." ,
]
# The last negative is deliberately ambiguous: a 1588 number is masked by design (it can still identify a business).


def build(n: int):
    rows = []
    for _ in range(n):
        tpl, kinds = R.choice(TEMPLATES)
        vals = {k: val(k) for k in kinds}
        text = tpl.format(t=R.choice(TITLE), bank=R.choice(BANK), **vals)
        rows.append((text, [(k, v) for k, v in vals.items()]))
    for neg in NEGATIVES[:-1]:
        rows.append((neg, []))
    return rows


def score(rows):
    tp, fp, fn = Counter(), Counter(), Counter()
    for text, gold in rows:
        found = {(h.kind, h.text) for h in find(text)}
        gold_set = set(gold)
        for g in gold_set:
            (tp if g in found else fn)[g[0]] += 1
        for f in found - gold_set:
            fp[f[0]] += 1
    kinds = sorted(set(tp) | set(fn) | set(fp))
    lines = ["| 종류 | 정밀도 | 재현율 | 정답 수 |", "|---|---|---|---|"]
    T = Counter()
    for k in kinds:
        p = tp[k] / (tp[k] + fp[k]) if tp[k] + fp[k] else 0
        r = tp[k] / (tp[k] + fn[k]) if tp[k] + fn[k] else 0
        lines.append(f"| {k} | {p:.3f} | {r:.3f} | {tp[k] + fn[k]} |")
        T["tp"] += tp[k]; T["fp"] += fp[k]; T["fn"] += fn[k]
    p = T["tp"] / (T["tp"] + T["fp"]); r = T["tp"] / (T["tp"] + T["fn"])
    lines.append(f"| 전체 | {p:.3f} | {r:.3f} | {T['tp'] + T['fn']} |")
    return "\n".join(lines), fp, fn


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000)
    a = ap.parse_args()
    table, fp, fn = score(build(a.n))
    print(table)


def hard() -> str:
    """Hand-written sentences in eval/hard.jsonl, written before any tuning on them."""
    import json
    rows = []
    for line in (Path(__file__).parent / "hard.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            rows.append((d["text"], [tuple(x) for x in d["pii"]]))
    return score(rows)
