"""Build backend/data/guas.json from a complete Zhouyi HTML source."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.request import urlopen

from bs4 import BeautifulSoup

SOURCE_URL = "http://mx.nthu.edu.tw/~ptchu/courses/yijing/text.htm"
ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "data" / "guas.json"

TRIGRAM_CODE = {
    "乾": [1, 1, 1],
    "坤": [0, 0, 0],
    "震": [1, 0, 0],
    "巽": [0, 1, 1],
    "坎": [0, 1, 0],
    "离": [1, 0, 1],
    "艮": [0, 0, 1],
    "兑": [1, 1, 0],
}

TRIGRAM_IMAGE = {
    "乾": "天",
    "坤": "地",
    "震": "雷",
    "巽": "风",
    "坎": "水",
    "离": "火",
    "艮": "山",
    "兑": "泽",
}

# Lower trigram, upper trigram, in the received King Wen order.
KING_WEN_TRIGRAMS = [
    ("乾", "乾"),
    ("坤", "坤"),
    ("震", "坎"),
    ("坎", "艮"),
    ("乾", "坎"),
    ("坎", "乾"),
    ("坎", "坤"),
    ("坤", "坎"),
    ("乾", "巽"),
    ("兑", "乾"),
    ("乾", "坤"),
    ("坤", "乾"),
    ("离", "乾"),
    ("乾", "离"),
    ("艮", "坤"),
    ("坤", "震"),
    ("震", "兑"),
    ("巽", "艮"),
    ("兑", "坤"),
    ("坤", "巽"),
    ("震", "离"),
    ("离", "艮"),
    ("坤", "艮"),
    ("震", "坤"),
    ("震", "乾"),
    ("乾", "艮"),
    ("震", "艮"),
    ("巽", "兑"),
    ("坎", "坎"),
    ("离", "离"),
    ("艮", "兑"),
    ("巽", "震"),
    ("艮", "乾"),
    ("乾", "震"),
    ("坤", "离"),
    ("离", "坤"),
    ("离", "巽"),
    ("兑", "离"),
    ("艮", "坎"),
    ("坎", "震"),
    ("兑", "艮"),
    ("震", "巽"),
    ("乾", "兑"),
    ("巽", "乾"),
    ("坤", "兑"),
    ("巽", "坤"),
    ("坎", "兑"),
    ("巽", "坎"),
    ("离", "兑"),
    ("巽", "离"),
    ("震", "震"),
    ("艮", "艮"),
    ("艮", "巽"),
    ("兑", "震"),
    ("离", "震"),
    ("艮", "离"),
    ("巽", "巽"),
    ("兑", "兑"),
    ("坎", "巽"),
    ("兑", "坎"),
    ("兑", "巽"),
    ("艮", "震"),
    ("离", "坎"),
    ("坎", "离"),
]

NAME_TRANSLATION = str.maketrans(
    {
        "訟": "讼",
        "師": "师",
        "謙": "谦",
        "隨": "随",
        "蠱": "蛊",
        "臨": "临",
        "觀": "观",
        "賁": "贲",
        "剝": "剥",
        "復": "复",
        "頤": "颐",
        "過": "过",
        "離": "离",
        "恆": "恒",
        "遯": "遁",
        "壯": "壮",
        "晉": "晋",
        "損": "损",
        "漸": "渐",
        "歸": "归",
        "豐": "丰",
        "兌": "兑",
        "渙": "涣",
        "節": "节",
        "濟": "济",
    }
)

YAO_RE = re.compile(r"^(初[九六]|[九六][二三四五]|上[九六])[:：](.+)$")
YONG_RE = re.compile(r"^(用[九六])[:：](.+)$")


def main() -> None:
    html = fetch_source()
    guas = parse_guas(html)
    validate_guas(guas)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(guas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(guas)} guas to {OUT_PATH}")


def fetch_source() -> str:
    raw = urlopen(SOURCE_URL, timeout=30).read()
    return raw.decode("big5", errors="replace")


def parse_guas(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    guas = []

    for gua_id, h3 in enumerate(soup.find_all("h3"), start=1):
        table = h3.find_next_sibling("table")
        if table is None:
            continue
        tds = table.find_all("td")
        if len(tds) < 4:
            continue

        trigram_text = clean(tds[1].get_text(" ", strip=True))
        parse_trigrams(trigram_text)
        lower, upper = KING_WEN_TRIGRAMS[gua_id - 1]
        name = simplify_name(clean(h3.get_text("", strip=True)))
        gua_ci = clean(tds[3].get_text("", strip=True))
        lines = collect_section_lines(table)
        yao, yong, tuan, da_xiang = parse_section(lines)

        guas.append(
            {
                "id": gua_id,
                "name": name,
                "full_name": full_name(name, upper, lower),
                "code": TRIGRAM_CODE[lower] + TRIGRAM_CODE[upper],
                "upper": upper,
                "lower": lower,
                "gua_ci": gua_ci,
                "tuan": tuan,
                "da_xiang": da_xiang,
                "yao": yao,
                **({"yong": yong} if yong else {}),
            }
        )

    return guas


def parse_trigrams(text: str) -> tuple[str, str]:
    simplified = simplify_name(text)
    match = re.search(r"([乾坤震巽坎离艮兑])下([乾坤震巽坎离艮兑])上", simplified)
    if not match:
        raise ValueError(f"cannot parse trigrams: {text}")
    lower, upper = match.groups()
    return lower, upper


def collect_section_lines(table) -> list[str]:
    lines = []
    node = table.find_next_sibling()
    while node and getattr(node, "name", None) not in {"h3", "h1"}:
        if getattr(node, "name", None) == "p":
            text = clean(node.get_text("", strip=True))
            if text:
                lines.append(text)
        node = node.find_next_sibling()
    return lines


def parse_section(lines: list[str]) -> tuple[list[dict], dict | None, str, str]:
    yao: list[dict] = []
    yong: dict | None = None
    tuan = ""
    da_xiang = ""
    last_yao: dict | None = None

    for line in lines:
        yao_match = YAO_RE.match(line)
        if yao_match:
            title, yao_ci = yao_match.groups()
            last_yao = {"title": title, "yao_ci": yao_ci}
            yao.append(last_yao)
            continue

        yong_match = YONG_RE.match(line)
        if yong_match:
            title, yao_ci = yong_match.groups()
            yong = {"title": title, "yao_ci": yao_ci}
            last_yao = None
            continue

        if line.startswith("彖曰") and not tuan:
            tuan = line
            continue

        if line.startswith("象曰"):
            if last_yao is not None and "xiao_xiang" not in last_yao:
                last_yao["xiao_xiang"] = line
            elif not da_xiang:
                da_xiang = line
            continue

    return yao, yong, tuan, da_xiang


def clean(text: str) -> str:
    text = re.sub(r"\s+", "", text)
    return text.replace("\u3000", "")


def simplify_name(text: str) -> str:
    return text.translate(NAME_TRANSLATION)


def full_name(name: str, upper: str, lower: str) -> str:
    if upper == lower:
        return f"{name}为{TRIGRAM_IMAGE[upper]}"
    return f"{TRIGRAM_IMAGE[upper]}{TRIGRAM_IMAGE[lower]}{name}"


def validate_guas(guas: list[dict]) -> None:
    if len(guas) != 64:
        raise ValueError(f"expected 64 guas, got {len(guas)}")
    codes = set()
    for gua in guas:
        if len(gua["yao"]) != 6:
            raise ValueError(f"{gua['id']} {gua['name']} has {len(gua['yao'])} yao lines")
        code = tuple(gua["code"])
        if code in codes:
            raise ValueError(f"duplicate code: {gua['name']} {code}")
        codes.add(code)


if __name__ == "__main__":
    main()
