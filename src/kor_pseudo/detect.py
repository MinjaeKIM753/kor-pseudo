"""Korean personal-information detectors.

Every detector is a regex plus a check that throws out look-alikes
(checksums, real dates, Luhn, or a nearby keyword). No model, no network.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Callable, Iterable


@dataclass(frozen=True)
class Hit:
    kind: str
    start: int
    end: int
    text: str


# ---------------------------------------------------------------- helpers

def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def _near(text: str, start: int, words: Iterable[str], before: int = 15) -> bool:
    window = text[max(0, start - before):start]
    return any(w in window for w in words)


def _luhn(num: str) -> bool:
    total, alt = 0, False
    for ch in reversed(num):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


# Digits must not touch other digits, so 0101234567890123 is not read as a phone number.
_L = r"(?<![\d])"
_R = r"(?![\d])"


# ---------------------------------------------------------------- RRN

_RRN = re.compile(_L + r"(\d{2})(\d{2})(\d{2})\s?[-–]?\s?([1-8])(\d{6})" + _R)


def _rrn_ok(m: re.Match) -> bool:
    yy, mm, dd, g = int(m[1]), int(m[2]), int(m[3]), int(m[4])
    century = {1: 1900, 2: 1900, 5: 1900, 6: 1900, 3: 2000, 4: 2000, 7: 2000, 8: 2000}[g]
    try:
        date(century + yy, mm, dd)
    except ValueError:
        return False
    # Numbers issued since Oct 2020 have no checksum, so a failed checksum is not a reason to drop it.
    return True


# ---------------------------------------------------------------- phone

_PL = r"(?<![\d\-])"
_MOBILE = re.compile(_PL + r"(?:\+?82[-\s]?0?|0)1[016789][-.\s]?\d{3,4}[-.\s]?\d{4}" + _R)
_LANDLINE = re.compile(
    _PL + r"(?:\+?82[-\s]?0?|0)(?:2|3[1-3]|4[1-4]|5[1-5]|6[1-4]|70)[-.)\s]\s?\d{3,4}[-.\s]\d{4}" + _R
)
_REP = re.compile(_L + r"1[5-9]\d{2}-\d{4}" + _R)  # 1588-xxxx style business numbers

# ---------------------------------------------------------------- others

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_CARD = re.compile(_L + r"\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{1,7}" + _R)
_BIZ = re.compile(_L + r"\d{3}-\d{2}-\d{5}" + _R)
_DRIVER = re.compile(_L + r"\d{2}-\d{2}-\d{6}-\d{2}" + _R)
_PASSPORT = re.compile(r"(?<![A-Za-z0-9])(?:[MSRODG]\d{8}|M\d{3}[A-Z]\d{4})(?![A-Za-z0-9])")
_ACCOUNT = re.compile(_L + r"(?:\d{2,7}(?:[-\s]\d{1,7}){1,4}|\d{10,14})" + _R)
# "버전 1.2.3.4", "v1.2.3.4": a version string, not an address. Only right before the number,
# so "server 10.0.0.1" is still an IP.
_VERSION = re.compile(r"(?:버전|(?<![A-Za-z])(?:version|ver\.?|v))\s*[:=]?\s*$", re.IGNORECASE)
_IP = re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])")

# Bank names as people actually write them, short forms included, plus transfer words.
_BANKS = (
    "은행", "뱅크", "계좌", "입금", "송금", "이체", "예금주", "환불",
    "신한", "국민", "KB", "우리", "하나", "기업", "IBK", "농협", "NH", "신협", "새마을", "수협", "우체국",
    "카카오", "카뱅", "토스", "케뱅", "케이뱅크", "iM", "대구", "부산", "경남", "광주", "전북", "제주",
    "SC제일", "제일", "씨티", "산업", "KDB",
)
# Words that mean the number next to a bank name is something else.
_NOT_ACCOUNT = ("주문", "영수증", "송장", "승인", "대표번호", "상담", "연락", "전화", "팩스", "사업자", "회원번호", "고객센터", "카드")
_DATE = re.compile(r"(?:19|20)\d{2}[-.\s]?(?:0[1-9]|1[0-2])[-.\s]?(?:0[1-9]|[12]\d|3[01])$")


def _account_ok(text: str, m: re.Match) -> bool:
    raw = m[0]
    d = _digits(raw)
    if not 10 <= len(d) <= 16 or _DATE.match(raw):
        return False
    groups = re.split(r"[-\s]", raw)
    if len(groups) == 4 and all(len(g) == 4 for g in groups):
        return False  # 4-4-4-4 is a card
    window = text[max(0, m.start() - 15):m.start()]
    hit = max((window.rfind(w) + len(w) for w in _BANKS if w in window), default=-1)
    if hit < 0:
        return False
    between = window[hit:]
    return not any(w in between for w in _NOT_ACCOUNT)


def _biz_ok(m: re.Match) -> bool:
    d = [int(c) for c in _digits(m[0])]
    w = [1, 3, 7, 1, 3, 7, 1, 3, 5]
    s = sum(a * b for a, b in zip(d[:9], w)) + (d[8] * 5) // 10
    return (10 - s % 10) % 10 == d[9]


# ---------------------------------------------------------------- address

_SIDO = (
    "서울특별시|서울시|서울|부산광역시|부산시|부산|대구광역시|대구시|대구|인천광역시|인천시|인천|"
    "광주광역시|광주시|광주|대전광역시|대전시|대전|울산광역시|울산시|울산|세종특별자치시|세종시|세종|"
    "경기도|경기|강원특별자치도|강원도|강원|충청북도|충북|충청남도|충남|전북특별자치도|전라북도|전북|"
    "전라남도|전남|경상북도|경북|경상남도|경남|제주특별자치도|제주도|제주"
)
_ADDRESS = re.compile(
    rf"(?:{_SIDO})\s+(?:[가-힣]+(?:시|군|구)\s+){{0,2}}(?:[가-힣]+(?:읍|면|동)\s+)?"
    r"[가-힣0-9]+(?:로|길)\s?\d+(?:-\d+)?(?:번길\s?\d+(?:-\d+)?)?"
    r"(?:\s*,?\s*(?:[가-힣A-Za-z0-9]+\s)?\d+동\s?\d+호|\s*,?\s*\d+호|\s*,?\s*\d+층)?"
)
_JIBUN = re.compile(
    rf"(?:{_SIDO})\s+(?:[가-힣]+(?:시|군|구)\s+){{1,2}}[가-힣0-9]+(?:동|리|가)\s+\d+(?:-\d+)?(?:번지)?"
)

# ---------------------------------------------------------------- names

SURNAMES = (
    "김 이 박 최 정 강 조 윤 장 임 한 오 서 신 권 황 안 송 류 유 전 홍 고 문 양 손 배 백 허 남 심 노 하 곽 성 차 주 "
    "우 구 민 진 나 지 엄 채 원 천 방 공 현 함 변 염 여 추 도 소 석 선 설 마 길 연 위 표 명 기 반 왕 금 옥 육 인 맹 "
    "제 모 탁 국 어 은 편 용 예 경 봉 사 부 황보 남궁 제갈 선우 독고 사공 서문"
).split()
_SUR = "|".join(sorted(SURNAMES, key=len, reverse=True))
_TITLES = (
    "님|씨|고객님|고객|회원님|회원|환자|선생님|선생|교수님|교수|대표님|대표|사장님|사장|"
    "부장님|부장|차장님|차장|과장님|과장|대리님|대리|주임|사원|팀장님|팀장|실장님|실장|이사님|이사|원장님|원장|"
    "학생|군|양|기자|변호사|의사|간호사|매니저|책임|선임|수석"
)
_NAME_TITLE = re.compile(rf"(?<![가-힣])((?:{_SUR})[가-힣]{{1,2}})\s?(?={_TITLES})")
_NAME_LABEL = re.compile(
    r"(?:성명|이름|고객명|환자명|신청인|신청자|보호자|담당자|예금주|수취인|수령인|받는\s?분|보내는\s?분|작성자|대표자|문의자|요청자|지원자|발신인|수신인|참석자)\s*[:：]?\s*"
    rf"((?:{_SUR})[가-힣]{{1,2}})(?![가-힣])"
)
# Words that look like surname + 1-2 syllables but are not names.
_NOT_NAMES = {
    "이번", "이전", "이후", "이상", "이하", "이미", "이제", "정말", "정도", "조금", "전화", "전체", "전에", "주소",
    "주문", "주말", "고객", "고객님", "신청", "신규", "장기", "한번", "한국", "오늘", "오전", "오후", "문의", "문제",
    "유지", "강제", "안내", "성함", "기본", "기존", "제가", "제출", "제품", "제공", "우리", "우선", "마지막", "하루",
    "이름", "성명", "기업", "지점", "본점", "은행", "회사", "법인", "개인", "일반", "우수", "담당", "방문", "변경", "도움", "소득", "선택", "연락", "연락처", "위해", "명의", "금액", "인증", "경우", "사용", "부분",
    "부탁", "공지", "현재", "원래", "구매", "지금", "진행", "나중", "남은", "서비스", "모든", "모두", "배송",
}


_TITLE_SET = set(_TITLES.split("|"))
_SUR_SET = set(SURNAMES)


def _rest_is_title(cand: str) -> bool:
    """'박과장' is surname + title, not a name."""
    for n in (2, 1):
        if cand[:n] in _SUR_SET and cand[n:] in _TITLE_SET:
            return True
    return False


def _names(text: str, known: Iterable[str]) -> list[Hit]:
    hits: list[Hit] = []
    for rx in (_NAME_TITLE, _NAME_LABEL):
        pos = 0
        while (m := rx.search(text, pos)) is not None:
            # Resume right after the label, not after the rejected word: "지원자 이름: 한소희".
            pos = m.start(1)
            if m[1] in _NOT_NAMES or _rest_is_title(m[1]) or any(t.startswith(m[1]) for t in _TITLE_SET):
                pos = m.start(1) if m.start(1) > m.start() else m.start() + 1
                continue
            hits.append(Hit("이름", m.start(1), m.end(1), m[1]))
            pos = m.end(1)
    for name in known:
        for m in re.finditer(re.escape(name), text):
            hits.append(Hit("이름", m.start(), m.end(), name))
    # Once a name is found anywhere, mask every other place it shows up bare too.
    seen = {h.text for h in hits}
    for name in seen:
        for m in re.finditer(rf"(?<![가-힣]){re.escape(name)}", text):
            hits.append(Hit("이름", m.start(), m.end(), name))
    return hits


# ---------------------------------------------------------------- run all

Detector = Callable[[str], Iterable[Hit]]


def _rx(kind: str, rx: re.Pattern, ok: Callable[[re.Match], bool] | None = None,
        context: tuple[str, ...] | None = None) -> Detector:
    def run(text: str) -> Iterable[Hit]:
        for m in rx.finditer(text):
            if ok and not ok(m):
                continue
            if context and not _near(text, m.start(), context):
                continue
            yield Hit(kind, m.start(), m.end(), m[0])
    return run


def _accounts(text: str) -> Iterable[Hit]:
    for m in _ACCOUNT.finditer(text):
        if _account_ok(text, m):
            yield Hit("계좌", m.start(), m.end(), m[0].strip())


DETECTORS: dict[str, Detector] = {
    "주민번호": _rx("주민번호", _RRN, _rrn_ok),
    "계좌": _accounts,
    "카드": _rx("카드", _CARD, lambda m: 13 <= len(_digits(m[0])) <= 19 and _luhn(_digits(m[0]))),
    "운전면허": _rx("운전면허", _DRIVER),
    "사업자번호": _rx("사업자번호", _BIZ, _biz_ok),
    "전화": lambda t: [*_rx("전화", _MOBILE)(t), *_rx("전화", _LANDLINE)(t), *_rx("전화", _REP)(t)],
    "여권": _rx("여권", _PASSPORT),
    "이메일": _rx("이메일", _EMAIL),
    "IP": lambda t: [h for h in _rx("IP", _IP)(t) if not _VERSION.search(t[max(0, h.start - 10):h.start])],
    "주소": lambda t: [*_rx("주소", _ADDRESS)(t), *_rx("주소", _JIBUN)(t)],
}

# Earlier kinds win when two hits overlap (an RRN also looks like an account number).
PRIORITY = list(DETECTORS) + ["이름"]


def find(text: str, kinds: Iterable[str] | None = None, known_names: Iterable[str] = (),
         extra: Iterable[Detector] = ()) -> list[Hit]:
    kinds = set(kinds) if kinds is not None else set(PRIORITY)
    hits: list[Hit] = []
    for kind, det in DETECTORS.items():
        if kind in kinds:
            hits.extend(det(text))
    if "이름" in kinds:
        hits.extend(_names(text, known_names))
    for det in extra:
        hits.extend(det(text))

    rank = {k: i for i, k in enumerate(PRIORITY)}
    hits.sort(key=lambda h: (rank.get(h.kind, 99), -(h.end - h.start), h.start))
    taken: list[Hit] = []
    for h in hits:
        if all(h.end <= t.start or h.start >= t.end for t in taken):
            taken.append(h)
    return sorted(taken, key=lambda h: h.start)
