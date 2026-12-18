# kor-pseudo

<p align="center">
  <img src="header.png" alt="kor-pseudo" width="640">
</p>

<p align="center">You hand it Korean text before an LLM call. The model gets tags instead of names and numbers, and you get the real values back in its answer.</p>

## What it is

| You bring | You get back |
|---|---|
| Text, a prompt or a chat `messages` list | The same text with `[이름_1]`, `[전화_1]` ... in place |
| The model's answer | The answer with the real values put back |
| Names you already know, if any | A tag map that never leaves your process |

No dependencies, no model download, no network. Regex plus checks.

## Why it matters

Korean customer data goes into prompts every day: support tickets, 상담 기록, 신청서. Most PII tools are built for English and miss 주민번호, 사업자번호 or a name followed by 고객님.

![What the model sees](flow.png)

The same value always gets the same tag, so the model can still say "the person in [이름_1] asked about [계좌_1]" and the answer comes back readable.

## What it finds

| Kind | How it decides |
|---|---|
| 주민번호, 외국인등록번호 | 13 digits, real birth date, gender digit 1 to 8 |
| 카드 | 13 to 19 digits that pass Luhn |
| 사업자번호 | `000-00-00000` with a valid check digit |
| 계좌 | digit groups with a bank word just before (은행, 농협, 카카오뱅크, 예금주 ...) |
| 전화 | mobile, landline, `+82`, 1588-style numbers |
| 주소 | road-name and lot-number addresses that start with a 시·도 |
| 이름 | surname + 1 to 2 syllables before a title (님, 고객님, 대리, 팀장 ...) or after a label (성명:, 예금주 ...). Once found, every other mention is tagged too |
| 이메일, IP, 여권, 운전면허 | format |

## How well it works

Two test sets, both in [`eval/`](eval).

| Set | Sentences | Precision | Recall |
|---|---|---|---|
| synthetic, from templates | 1,000 | 1.000 | 1.000 |
| hand-written hard cases | 30 | 0.944 | 0.607 |

The synthetic set uses the same patterns the detectors were built on, so read it as a regression check. The hard set was written before tuning and is the honest number. What it misses today:

| Missed | Example |
|---|---|
| a name with no title or label | `안녕하세요 김지수입니다` |
| short bank names | `신한 110-123-456789`, `토스 1000-...` |
| numbers in Hangul or split apart | `공일공 일이삼사`, `앞자리 950315 뒷자리 ...` |
| addresses without a 시·도 | `판교역로 235` |
| obfuscated email, romanised names | `minjae.kim(at)gmail.com`, `Kim Minjae` |

## Install and run

```bash
pip install git+https://github.com/MinjaeKIM753/kor-pseudo
```

```python
from kor_pseudo import Pseudonymizer

p = Pseudonymizer()
safe = p.mask("성명: 김민재, 연락처 010-1234-5678")
# '성명: [이름_1], 연락처 [전화_1]'

answer = call_your_llm(safe)
p.unmask(answer)          # real values back
```

Around an existing client:

```python
ask = p.wrap(call_your_llm)          # masks the prompt, messages= and system=, unmasks the reply
ask("김민재 고객님 문의 요약해 줘", messages=[...])
```

`unmask` also accepts what models tend to write back: `[ 이름_1 ]`, `【이름_1】`, `[이름 1]`. Keep one `Pseudonymizer` per conversation so tags stay stable across turns. `p.mapping` holds the originals; keep it out of logs.

## Next

- [ ] a small Korean NER model as an optional extra, for names with no title
- [ ] more bank names and Hangul digits
- [ ] grow the hard set from real (scrubbed) support text

## 한국어

LLM에 보내기 전에 이름, 주민번호, 전화번호, 계좌, 주소 같은 개인정보를 `[이름_1]` 같은 태그로 바꾸고, 답이 오면 원래 값으로 되돌립니다. 같은 값은 항상 같은 태그가 되므로 모델이 문맥을 잃지 않습니다. 정규식과 체크섬만 쓰기 때문에 외부로 나가는 데이터가 없습니다. 위 표의 한계(호칭 없는 이름, 짧은 은행명 등)는 다음 버전에서 보완합니다.

MIT.
