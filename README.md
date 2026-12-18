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

Three test sets, all in [`eval/`](eval).

| Set | Sentences | v0.1 precision / recall | now |
|---|---|---|---|
| synthetic, from templates | 1,000 | 1.000 / 1.000 | 1.000 / 1.000 |
| hard cases | 30 | 0.944 / 0.607 | 0.950 / 0.679 |
| hard cases 2, bank-heavy | 50 | 0.708 / 0.436 | 1.000 / 0.974 |

Read these with care. The synthetic set uses the same patterns the detectors were built on. Both hard sets were written before the changes they measure, but by the same person who then made the changes, so they are not a blind test. A set written by someone else is the next step.

Accounts on hard set 2 went from 4 of 23 found to 23 of 23. The fix was three things together:

| | |
|---|---|
| Short bank names | 신한, 국민, KB, 우리, 하나, 기업, IBK, 농협, 카뱅, 토스, 케뱅, 새마을, 수협, 우체국, iM, SC제일 ... |
| Number shape | 10 to 16 digits, grouped or not. A date or a 4-4-4-4 card shape is not an account |
| Words in between | 주문, 영수증, 송장, 승인, 대표번호, 카드 between the bank name and the number cancel it. 신한카드 승인번호 is not an account |

What it still misses:

| Missed | Example |
|---|---|
| a name with no title or label | `안녕하세요 김지수입니다`, `국민 123401-04-567890 김하늘` |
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
- [x] short bank names
- [ ] Hangul digits
- [ ] grow the hard set from real (scrubbed) support text

## 한국어

LLM에 보내기 전에 이름, 주민번호, 전화번호, 계좌, 주소 같은 개인정보를 `[이름_1]` 같은 태그로 바꾸고, 답이 오면 원래 값으로 되돌립니다. 같은 값은 항상 같은 태그가 되므로 모델이 문맥을 잃지 않습니다. 정규식과 체크섬만 쓰기 때문에 외부로 나가는 데이터가 없습니다. 짧은 은행명(신한, 카뱅, 토스 등)도 이제 잡습니다. 호칭 없는 이름과 한글로 쓴 숫자는 아직 놓칩니다.

MIT.
