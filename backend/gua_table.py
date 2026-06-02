"""Hexagram table loading, validation, and text-selection rules."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

Code = list[int]
Gua = dict[str, Any]


class GuaTableError(ValueError):
    """Raised when gua data or user-supplied gua input is invalid."""


def coerce_code(value: Any) -> Code:
    if not isinstance(value, list) or len(value) != 6:
        raise GuaTableError("code must be a list of six 0/1 values")
    code: Code = []
    for item in value:
        if item not in (0, 1):
            raise GuaTableError("code must contain only 0 or 1")
        code.append(int(item))
    return code


def coerce_changing(value: Any) -> list[int]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise GuaTableError("changing must be a list of indexes")

    changing: list[int] = []
    for item in value:
        if not isinstance(item, int) or not 0 <= item <= 5:
            raise GuaTableError("changing indexes must be integers from 0 to 5")
        changing.append(item)

    if len(set(changing)) != len(changing):
        raise GuaTableError("changing indexes must not repeat")

    return sorted(changing)


class GuaTable:
    def __init__(self, guas: list[Gua]):
        self.guas = guas
        self.by_code: dict[tuple[int, ...], Gua] = {}
        self.by_id: dict[int, Gua] = {}
        self._validate()

    @classmethod
    def load(cls, path: str | Path) -> "GuaTable":
        data_path = Path(path)
        if not data_path.exists():
            raise FileNotFoundError(
                f"{data_path} does not exist; run backend/tools/build_guas_json.py first"
            )
        with data_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, list):
            raise GuaTableError("guas.json must contain a list")
        return cls(data)

    def _validate(self) -> None:
        if len(self.guas) != 64:
            raise GuaTableError(f"expected 64 guas, got {len(self.guas)}")

        for gua in self.guas:
            try:
                gua_id = int(gua["id"])
                code = coerce_code(gua["code"])
                yao = gua["yao"]
            except (KeyError, TypeError, ValueError) as exc:
                raise GuaTableError(f"invalid gua item: {gua!r}") from exc

            if not isinstance(yao, list) or len(yao) != 6:
                raise GuaTableError(f"gua {gua_id} must have six yao lines")
            for index, line in enumerate(yao):
                if not line.get("title") or not line.get("yao_ci"):
                    raise GuaTableError(f"gua {gua_id} line {index} is incomplete")

            code_key = tuple(code)
            if code_key in self.by_code:
                raise GuaTableError(f"duplicate code: {code}")
            if gua_id in self.by_id:
                raise GuaTableError(f"duplicate id: {gua_id}")

            gua["code"] = code
            self.by_code[code_key] = gua
            self.by_id[gua_id] = gua

        missing_ids = set(range(1, 65)) - set(self.by_id)
        if missing_ids:
            raise GuaTableError(f"missing gua ids: {sorted(missing_ids)}")

    def find_gua(self, code: Code) -> Gua:
        key = tuple(coerce_code(code))
        try:
            return self.by_code[key]
        except KeyError as exc:
            raise GuaTableError(f"unknown gua code: {list(key)}") from exc

    def to_zhi_code(self, code: Code, changing: list[int]) -> Code | None:
        changing = coerce_changing(changing)
        if not changing:
            return None
        new_code = coerce_code(code)[:]
        for index in changing:
            new_code[index] = 1 - new_code[index]
        return new_code

    def to_zhi_gua(self, code: Code, changing: list[int]) -> Gua | None:
        zhi_code = self.to_zhi_code(code, changing)
        if zhi_code is None:
            return None
        return self.find_gua(zhi_code)

    def select_texts(self, code: Code, changing: list[int]) -> dict[str, Any]:
        """Select canonical text according to Zhu Xi's moving-line rule."""

        code = coerce_code(code)
        changing = coerce_changing(changing)
        ben = self.find_gua(code)
        zhi = self.to_zhi_gua(code, changing)
        n_changing = len(changing)
        key_texts: list[dict[str, Any]] = []

        def add_gua(source: str, gua: Gua, priority: str) -> None:
            key_texts.append(
                {
                    "source": source,
                    "kind": "卦辞",
                    "gua": gua["full_name"],
                    "title": "卦辞",
                    "text": gua["gua_ci"],
                    "priority": priority,
                }
            )

        def add_line(source: str, gua: Gua, index: int, priority: str) -> None:
            line = gua["yao"][index]
            key_texts.append(
                {
                    "source": source,
                    "kind": "爻辞",
                    "gua": gua["full_name"],
                    "index": index,
                    "title": line["title"],
                    "text": line["yao_ci"],
                    "priority": priority,
                }
            )

        def add_yong(gua: Gua, priority: str) -> bool:
            yong = gua.get("yong")
            if not yong:
                return False
            key_texts.append(
                {
                    "source": "本卦",
                    "kind": "用辞",
                    "gua": gua["full_name"],
                    "title": yong["title"],
                    "text": yong["yao_ci"],
                    "priority": priority,
                }
            )
            return True

        if n_changing == 0:
            rule = "无变爻：以本卦卦辞为主。"
            add_gua("本卦", ben, "main")
        elif n_changing == 1:
            rule = "一变：以本卦该变爻爻辞为主。"
            add_line("本卦", ben, changing[0], "main")
        elif n_changing == 2:
            rule = "二变：看本卦两条变爻爻辞，以上爻为主。"
            primary = max(changing)
            for index in changing:
                add_line("本卦", ben, index, "main" if index == primary else "support")
        elif n_changing == 3:
            rule = "三变：本卦卦辞为贞、为主；之卦卦辞为悔、为辅。"
            add_gua("本卦", ben, "main")
            if zhi is not None:
                add_gua("之卦", zhi, "support")
        elif n_changing == 4:
            rule = "四变：看之卦两条不变爻爻辞，以下爻为主。"
            unchanged = [index for index in range(6) if index not in changing]
            primary = min(unchanged)
            if zhi is None:
                raise GuaTableError("changing lines require a resulting gua")
            for index in unchanged:
                add_line("之卦", zhi, index, "main" if index == primary else "support")
        elif n_changing == 5:
            rule = "五变：看之卦唯一不变爻爻辞。"
            unchanged = [index for index in range(6) if index not in changing]
            if zhi is None:
                raise GuaTableError("changing lines require a resulting gua")
            add_line("之卦", zhi, unchanged[0], "main")
        elif n_changing == 6:
            rule = "六变：乾坤用九/用六；其余以之卦卦辞为主。"
            if not add_yong(ben, "main"):
                if zhi is None:
                    raise GuaTableError("changing lines require a resulting gua")
                add_gua("之卦", zhi, "main")
        else:
            raise GuaTableError("invalid changing-line count")

        return {
            "n_changing": n_changing,
            "rule": rule,
            "key_texts": key_texts,
            "prompt_lines": [format_key_text(item) for item in key_texts],
        }


def format_key_text(item: dict[str, Any]) -> str:
    prefix = f"{item['source']}《{item['gua']}》{item['title']}"
    if item.get("priority") == "main":
        prefix += "（主）"
    elif item.get("priority") == "support":
        prefix += "（辅）"
    return f"{prefix}：{item['text']}"


def public_gua(gua: Gua | None, include_text: bool = False) -> dict[str, Any] | None:
    if gua is None:
        return None
    data: dict[str, Any] = {
        "id": gua["id"],
        "name": gua["name"],
        "full_name": gua["full_name"],
        "code": gua["code"],
        "upper": gua["upper"],
        "lower": gua["lower"],
    }
    if include_text:
        data["gua_ci"] = gua["gua_ci"]
    return data

