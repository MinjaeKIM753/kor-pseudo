import pytest
import sys
from pathlib import Path

from kor_pseudo import Pseudonymizer, find

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
import synth  # noqa: E402


def kinds(text):
    return [(h.kind, h.text) for h in find(text)]


def test_round_trip_and_same_tag_for_same_value():
    p = Pseudonymizer()
    t = "김민재 고객님 010-1234-5678, 다시 010 1234 5678 로 연락 바랍니다. 김민재님 감사합니다."
    m = p.mask(t)
    assert "김민재" not in m and "5678" not in m
    assert m.count("[이름_1]") == 2 and m.count("[전화_1]") == 2
    assert p.unmask(m).replace("010 1234 5678", "010-1234-5678") == t.replace("010 1234 5678", "010-1234-5678")


def test_unmask_tolerates_model_formatting():
    p = Pseudonymizer()
    p.mask("이서연 대리")
    assert p.unmask("[ 이름_1 ]님, 【이름_1】, [이름 1]") == "이서연님, 이서연, 이서연"
    assert p.unmask("[이름_9] 그대로") == "[이름_9] 그대로"


def test_rrn_needs_a_real_date():
    assert kinds("950315-1234567") == [("주민번호", "950315-1234567")]
    assert kinds("951345-1234567") == []          # month 13


def test_card_needs_luhn():
    assert kinds("4111-1111-1111-1111") == [("카드", "4111-1111-1111-1111")]
    assert kinds("4111-1111-1111-1112") == []


def test_account_needs_bank_word():
    assert kinds("국민은행 123456-01-234567") == [("계좌", "123456-01-234567")]
    assert kinds("송장번호 123456-01-234567") == []


def test_titles_are_not_names():
    assert kinds("박과장님이 확인했고 선생님께 전달") == []
    assert kinds("이번 주 정말 감사합니다") == []


def test_names_by_title_and_label():
    assert kinds("성명: 홍길동") == [("이름", "홍길동")]
    assert kinds("최민준 팀장님") == [("이름", "최민준")]
    assert kinds("남궁민수 님") == [("이름", "남궁민수")]


def test_known_names():
    p = Pseudonymizer(known_names=["민재"])
    assert p.mask("민재가 왔어요") == "[이름_1]가 왔어요"


def test_address():
    assert kinds("서울특별시 강남구 테헤란로 152, 12층") == [("주소", "서울특별시 강남구 테헤란로 152, 12층")]


def test_wrap_masks_in_and_unmasks_out():
    p = Pseudonymizer()
    seen = {}

    def llm(prompt, **kw):
        seen["prompt"] = prompt
        seen["messages"] = kw.get("messages")
        return "[이름_1]님께 [전화_1]로 연락드릴게요"

    out = p.wrap(llm)("정하은 고객님 번호는 010-5555-6666", messages=[{"role": "user", "content": "정하은님"}])
    assert "정하은" not in seen["prompt"] and seen["messages"][0]["content"] == "[이름_1]님"
    assert out == "정하은님께 010-5555-6666로 연락드릴게요"


def test_synthetic_regression():
    table, fp, fn = synth.score(synth.build(300))
    assert sum(fp.values()) == 0 and sum(fn.values()) == 0, table


@pytest.mark.parametrize("text,acct", [
    ("신한 110-432-987654 로 보내주세요", "110-432-987654"),
    ("카뱅 3333-12-3456789", "3333-12-3456789"),
    ("토스 1000-0123-4567", "1000-0123-4567"),
    ("이체할 곳 우리은행 1002345678901", "1002345678901"),
    ("입금 계좌는 하나 620 123456 78901 입니다", "620 123456 78901"),
])
def test_short_bank_names(text, acct):
    assert ("계좌", acct) in kinds(text)


@pytest.mark.parametrize("text", [
    "신한카드 승인번호 30012345 확인",
    "농협 하나로마트 영수증 번호 1234-5678-9012",
    "카카오 주문 1234567890 배송 시작",
    "토스 앱에서 송금 내역 2026-12-18 확인",
    "버전 1.2.3.4 배포 완료",
])
def test_bank_words_without_accounts(text):
    assert kinds(text) == []


def test_ip_after_word_with_v_is_still_ip():
    from kor_pseudo import find
    assert [h.kind for h in find("server 10.0.0.12 접속 안 됨")] == ["IP"]
    assert [h.kind for h in find("서버 IP: 192.168.0.7")] == ["IP"]
    assert find("버전 1.2.3.4 배포") == []
    assert find("v1.2.3.4 릴리스") == []
