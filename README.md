# kor-pseudo

<p align="center">
  <img src="header.png" alt="kor-pseudo: 개인정보를 태그로 바꿔 LLM에 보내고, 답이 오면 원래 값으로 되돌립니다. 이름, 전화, 주소, 주민번호, 카드, 계좌를 찾습니다." width="820">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.9%2B-3776ab" alt="python 3.9+">
  <img src="https://img.shields.io/badge/의존성-0-brightgreen" alt="의존성 없음">
  <img src="https://img.shields.io/badge/네트워크·모델-없음-brightgreen" alt="네트워크·모델 없음">
  <img src="https://img.shields.io/badge/license-MIT-lightgrey" alt="MIT">
</p>

<p align="center">LLM에 보내기 전에 한국어 글 속 개인정보를 태그로 바꾸고, 답이 오면 원래 값으로 되돌립니다.</p>

![모델에게는 태그만 보입니다](flow.png)

같은 값은 항상 같은 태그가 됩니다. 모델이 "[이름_1]님의 [계좌_1]로 환불"이라고 답해도 되돌리면 자연스럽게 읽힙니다.

## 바로 쓰기

```bash
pip install git+https://github.com/MinjaeKIM753/kor-pseudo
```

```python
from kor_pseudo import Pseudonymizer

p = Pseudonymizer()
safe = p.mask("성명: 김민재, 연락처 010-1234-5678")   # '성명: [이름_1], 연락처 [전화_1]'
p.unmask(call_your_llm(safe))                          # 원래 값으로 되돌림

ask = p.wrap(call_your_llm)   # 프롬프트, messages=, system=을 가리고 답은 되돌림
```

대화 하나에 `Pseudonymizer` 하나를 쓰면 턴이 바뀌어도 태그가 유지됩니다. 모델이 `[ 이름_1 ]`, `【이름_1】`처럼 태그를 조금 바꿔 써도 알아봅니다. 원래 값은 `p.mapping`에 있으니 로그에 남기지 마세요.

## 찾는 것

| 종류 | 판단 |
|---|---|
| 주민·외국인등록번호 | 13자리 + 실제 생년월일 + 성별 자리 |
| 카드 / 사업자번호 | Luhn / 검증 숫자 |
| 계좌 | 앞에 은행 이름이나 약칭(신한, KB, 카뱅, 토스 …)이 있는 10~16자리 |
| 전화 | 휴대폰, 일반전화, `+82`, 1588 대표번호 |
| 주소 | 시·도로 시작하는 도로명·지번 주소 |
| 이름 | 호칭 앞(님, 고객님, 팀장)이나 라벨 뒤(성명:, 예금주)의 성 + 1~2글자 |
| 이메일, IP, 여권, 운전면허 | 형식 |

## 얼마나 찾나

| 세트 | 문장 | 정밀도 | 재현율 |
|---|---|---|---|
| 합성 문장 | 1,000 | 1.000 | 1.000 |
| 어려운 문장 | 30 | 0.950 | 0.679 |
| 어려운 문장 2 (계좌 위주) | 50 | 1.000 | 0.974 |

합성 세트는 탐지 규칙과 같은 패턴으로 만들었고, 어려운 세트는 쓴 사람과 고친 사람이 같아 블라인드 테스트가 아닙니다. 처음 버전은 어려운 문장에서 재현율 0.607이었습니다. 세트는 [`eval/`](eval)에 있습니다.

<details>
<summary>아직 놓치는 것</summary>

| 경우 | 예 |
|---|---|
| 호칭·라벨 없는 이름 | `안녕하세요 김지수입니다` |
| 한글로 쓰거나 나눠 쓴 숫자 | `공일공 일이삼사`, `앞자리 950315 뒷자리 …` |
| 시·도 없이 시작하는 주소 | `판교역로 235` |
| 변형한 이메일, 로마자 이름 | `minjae.kim(at)gmail.com`, `Kim Minjae` |
</details>

## 다음 할 일

- [ ] 호칭 없는 이름을 위한 작은 한국어 NER (선택 설치)
- [ ] 한글로 쓴 숫자
- [ ] 다른 사람이 쓴 블라인드 세트로 다시 재기

MIT
