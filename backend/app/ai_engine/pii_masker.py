from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![A-Za-z0-9.-])"
)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?86[-\s]?)?1[3-9]\d{9}(?!\d)")
LABELED_CODE_RE = re.compile(r"(学号|工号|学生证号|编号)\s*([:：])\s*([A-Za-z0-9_-]{4,20})")
LABELED_NAME_RE = re.compile(r"(姓名|学生姓名|提交人|作者)\s*([:：])\s*([\u4e00-\u9fa5·]{2,6})")


@dataclass
class PiiMaskResult:
    masked_text: str
    counts: dict[str, int] = field(default_factory=dict)
    total_masked: int = 0
    summary_text: str = "未检出敏感个人信息"


class PiiMasker:
    """Mask student/user PII (real_name, username, user_code, phone, email) before external LLM calls."""

    @staticmethod
    def mask(
        text: str,
        *,
        real_names: Iterable[str] = (),
        usernames: Iterable[str] = (),
        user_codes: Iterable[str] = (),
        phones: Iterable[str] = (),
        emails: Iterable[str] = (),
    ) -> PiiMaskResult:
        if not text:
            return PiiMaskResult(masked_text="", counts={}, total_masked=0, summary_text="未检出敏感个人信息")

        result = text
        counts: dict[str, int] = {
            "email": 0,
            "phone": 0,
            "user_code": 0,
            "name": 0,
            "username": 0,
        }

        # 1. Exact known emails
        for email in sorted({e.strip() for e in emails if e and e.strip()}, key=len, reverse=True):
            pattern = re.compile(re.escape(email), re.IGNORECASE)
            result, n = pattern.subn("[已脱敏邮箱]", result)
            counts["email"] += n

        # 2. Regex emails
        result, n = EMAIL_RE.subn("[已脱敏邮箱]", result)
        counts["email"] += n

        # 3. Exact known phones
        for phone in sorted({p.strip() for p in phones if p and p.strip()}, key=len, reverse=True):
            pattern = re.compile(re.escape(phone))
            result, n = pattern.subn("[已脱敏手机号]", result)
            counts["phone"] += n

        # 4. Regex Chinese mobile numbers
        result, n = PHONE_RE.subn("[已脱敏手机号]", result)
        counts["phone"] += n

        # 5. Exact known user_codes (6-digit student_no / 8-digit teacher_no)
        for code in sorted({c.strip() for c in user_codes if c and len(c.strip()) >= 4}, key=len, reverse=True):
            pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(code)}(?![A-Za-z0-9])")
            result, n = pattern.subn("[已脱敏学工号]", result)
            counts["user_code"] += n

        # 6. Labeled user_code pattern
        def _mask_labeled_code(m: re.Match[str]) -> str:
            if "[已脱敏" in m.group(3):
                return m.group(0)
            counts["user_code"] += 1
            return f"{m.group(1)}{m.group(2)}[已脱敏学工号]"

        result = LABELED_CODE_RE.sub(_mask_labeled_code, result)

        # 7. Exact known real_names
        for name in sorted({nm.strip() for nm in real_names if nm and len(nm.strip()) >= 2}, key=len, reverse=True):
            pattern = re.compile(re.escape(name))
            result, n = pattern.subn("[已脱敏姓名]", result)
            counts["name"] += n

        # 8. Exact known usernames
        for uname in sorted({un.strip() for un in usernames if un and len(un.strip()) >= 2}, key=len, reverse=True):
            if uname in {nm.strip() for nm in real_names if nm}:
                continue
            pattern = re.compile(re.escape(uname))
            result, n = pattern.subn("[已脱敏用户名]", result)
            counts["username"] += n

        # 9. Labeled name pattern
        def _mask_labeled_name(m: re.Match[str]) -> str:
            if "[已脱敏" in m.group(3):
                return m.group(0)
            counts["name"] += 1
            return f"{m.group(1)}{m.group(2)}[已脱敏姓名]"

        result = LABELED_NAME_RE.sub(_mask_labeled_name, result)

        label_map = {
            "name": "姓名",
            "username": "用户名",
            "user_code": "学工号",
            "phone": "手机号",
            "email": "邮箱",
        }
        parts = [f"{label_map[k]} {v} 处" for k, v in counts.items() if v > 0]
        total = sum(counts.values())
        summary_text = f"已脱敏：{'、'.join(parts)}" if parts else "未检出敏感个人信息"
        return PiiMaskResult(
            masked_text=result,
            counts={k: v for k, v in counts.items() if v > 0},
            total_masked=total,
            summary_text=summary_text,
        )
