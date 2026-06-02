"""Hexagram casting algorithms."""

from __future__ import annotations

import random
from typing import Protocol


class RandomLike(Protocol):
    def choice(self, seq: list[int]) -> int: ...


def cast_coins(rng: RandomLike | None = None) -> tuple[list[int], list[int]]:
    """Cast one hexagram with the traditional three-coin method.

    Returns:
        code: six lines from bottom to top, 1 for yang and 0 for yin.
        changing: zero-based indexes of moving lines.
    """

    rng = rng or random.SystemRandom()
    code: list[int] = []
    changing: list[int] = []

    for index in range(6):
        total = sum(rng.choice([2, 3]) for _ in range(3))
        if total == 6:
            code.append(0)
            changing.append(index)
        elif total == 7:
            code.append(1)
        elif total == 8:
            code.append(0)
        elif total == 9:
            code.append(1)
            changing.append(index)
        else:  # Defensive guard; impossible with three 2/3 coins.
            raise RuntimeError(f"invalid coin total: {total}")

    return code, changing


# —— 梅花易数：先天八卦数 → 三爻（自下而上，1阳0阴）——
XIANTIAN_TRIGRAMS: dict[int, tuple[str, list[int]]] = {
    1: ("乾", [1, 1, 1]),
    2: ("兑", [1, 1, 0]),
    3: ("离", [1, 0, 1]),
    4: ("震", [1, 0, 0]),
    5: ("巽", [0, 1, 1]),
    6: ("坎", [0, 1, 0]),
    7: ("艮", [0, 0, 1]),
    8: ("坤", [0, 0, 0]),
}

EARTHLY_BRANCHES = "子丑寅卯辰巳午未申酉戌亥"


def _trigram_num(value: int) -> int:
    """Map a raw number to a 1-8 trigram index (multiples of 8 wrap to 8)."""
    rem = value % 8
    return 8 if rem == 0 else rem


def _moving_pos(value: int) -> int:
    """Map a raw number to a 1-6 moving-line position (multiples of 6 wrap to 6)."""
    rem = value % 6
    return 6 if rem == 0 else rem


def _assemble(upper_num: int, lower_num: int, moving: int) -> tuple[list[int], list[int], str, str]:
    """Build the six lines (bottom to top) and the single moving line."""
    upper_name, upper_lines = XIANTIAN_TRIGRAMS[upper_num]
    lower_name, lower_lines = XIANTIAN_TRIGRAMS[lower_num]
    code = lower_lines + upper_lines      # lower trigram = lines 1-3, upper = lines 4-6
    changing = [moving - 1]               # Plum-blossom yields exactly one moving line
    return code, changing, upper_name, lower_name


def cast_by_numbers(n1: int, n2: int) -> tuple[list[int], list[int], dict]:
    """Plum-blossom casting from two numbers.

    First number -> upper trigram, second -> lower trigram, their sum -> moving line.
    Returns (code, changing, detail).
    """
    upper_num = _trigram_num(n1)
    lower_num = _trigram_num(n2)
    moving = _moving_pos(n1 + n2)
    code, changing, upper_name, lower_name = _assemble(upper_num, lower_num, moving)
    detail = {
        "method": "number",
        "numbers": [n1, n2],
        "upper_num": upper_num,
        "lower_num": lower_num,
        "moving": moving,
        "upper": upper_name,
        "lower": lower_name,
    }
    return code, changing, detail


def cast_by_time(dt) -> tuple[list[int], list[int], dict]:
    """Plum-blossom casting from a moment in time.

    upper = (year-branch + month + day) ; lower = upper-sum + hour-branch ; moving = lower-sum.
    Year and hour use their Earthly-Branch ordinal (1-12); month/day use the civil
    calendar — a common simplified variant suitable for demonstration.
    Returns (code, changing, detail).
    """
    year_zhi = ((dt.year - 4) % 12) + 1            # 子=1 … 亥=12
    hour_zhi = ((dt.hour + 1) // 2) % 12 + 1       # 23-1时=子 … 21-23时=亥
    month, day = dt.month, dt.day

    upper_sum = year_zhi + month + day
    lower_sum = upper_sum + hour_zhi
    upper_num = _trigram_num(upper_sum)
    lower_num = _trigram_num(lower_sum)
    moving = _moving_pos(lower_sum)
    code, changing, upper_name, lower_name = _assemble(upper_num, lower_num, moving)
    detail = {
        "method": "time",
        "year_zhi": EARTHLY_BRANCHES[year_zhi - 1],
        "year_zhi_num": year_zhi,
        "month": month,
        "day": day,
        "hour_zhi": EARTHLY_BRANCHES[hour_zhi - 1],
        "hour_zhi_num": hour_zhi,
        "upper_sum": upper_sum,
        "lower_sum": lower_sum,
        "upper_num": upper_num,
        "lower_num": lower_num,
        "moving": moving,
        "upper": upper_name,
        "lower": lower_name,
        "label": f"{dt.year}年{month}月{day}日 {dt.hour:02d}时 · {EARTHLY_BRANCHES[year_zhi - 1]}年{EARTHLY_BRANCHES[hour_zhi - 1]}时",
    }
    return code, changing, detail


