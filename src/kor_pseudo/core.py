from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from .detect import Detector, Hit, find


@dataclass
class Pseudonymizer:
    """Swap personal information for tags before an LLM call, and put it back after.

    >>> p = Pseudonymizer()
    >>> p.mask("김민재 고객님 010-1234-5678로 연락 주세요")
    '[이름_1] 고객님 [전화_1]로 연락 주세요'
    >>> p.unmask("[이름_1]님께 [전화_1]로 안내드렸습니다")
    '김민재님께 010-1234-5678로 안내드렸습니다'
    """

    kinds: Iterable[str] | None = None
    known_names: Iterable[str] = ()
    extra: Iterable[Detector] = ()
    tag: Callable[[str, int], str] = lambda kind, n: f"[{kind}_{n}]"
    _fwd: dict[tuple[str, str], str] = field(default_factory=dict, repr=False)
    _back: dict[str, str] = field(default_factory=dict, repr=False)
    _count: dict[str, int] = field(default_factory=dict, repr=False)
    findings: list[Hit] = field(default_factory=list, repr=False)

    def _key(self, h: Hit) -> tuple[str, str]:
        norm = re.sub(r"[\s\-.]", "", h.text) if h.kind not in ("이름", "주소", "이메일") else h.text
        return h.kind, norm

    def mask(self, text: str) -> str:
        hits = find(text, self.kinds, self.known_names, self.extra)
        self.findings.extend(hits)
        out, pos = [], 0
        for h in hits:
            key = self._key(h)
            if key not in self._fwd:
                n = self._count.get(h.kind, 0) + 1
                self._count[h.kind] = n
                t = self.tag(h.kind, n)
                self._fwd[key] = t
                self._back[t] = h.text
            out.append(text[pos:h.start])
            out.append(self._fwd[key])
            pos = h.end
        out.append(text[pos:])
        return "".join(out)

    def unmask(self, text: str) -> str:
        if not self._back:
            return text

        def put_back(m: re.Match) -> str:
            tag = f"[{m[1]}_{m[2]}]"
            return self._back.get(tag, m[0])

        # Models sometimes write [ 이름_1 ], 【이름_1】 or [이름 1]. Accept those too.
        return re.sub(r"[\[【［]\s*([가-힣A-Za-z]+)[\s_]?(\d+)\s*[\]】］]", put_back, text)

    @property
    def mapping(self) -> dict[str, str]:
        """tag -> original. Keep this out of logs."""
        return dict(self._back)

    def reset(self) -> None:
        self._fwd.clear(); self._back.clear(); self._count.clear(); self.findings.clear()

    # -------------------------------------------------------- LLM helpers
    def mask_messages(self, messages: list[dict]) -> list[dict]:
        """Mask string content (and text blocks) in chat messages. Returns new dicts."""
        out = []
        for m in messages:
            m = dict(m)
            c = m.get("content")
            if isinstance(c, str):
                m["content"] = self.mask(c)
            elif isinstance(c, list):
                m["content"] = [
                    {**b, "text": self.mask(b["text"])} if isinstance(b, dict) and isinstance(b.get("text"), str) else b
                    for b in c
                ]
            out.append(m)
        return out

    def wrap(self, fn: Callable[..., str]) -> Callable[..., str]:
        """Wrap a function that takes a prompt string (first arg) or messages= and returns text."""

        def inner(*args: Any, **kwargs: Any) -> str:
            if args and isinstance(args[0], str):
                args = (self.mask(args[0]), *args[1:])
            if isinstance(kwargs.get("messages"), list):
                kwargs["messages"] = self.mask_messages(kwargs["messages"])
            if isinstance(kwargs.get("system"), str):
                kwargs["system"] = self.mask(kwargs["system"])
            result = fn(*args, **kwargs)
            return self.unmask(result) if isinstance(result, str) else result

        return inner


def mask(text: str, **kw: Any) -> tuple[str, Pseudonymizer]:
    p = Pseudonymizer(**kw)
    return p.mask(text), p
