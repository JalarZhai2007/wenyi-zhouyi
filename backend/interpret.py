"""Prompt construction and DeepSeek-compatible interpretation calls."""

from __future__ import annotations

import json
import os
from typing import Any

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

if load_dotenv is not None:
    load_dotenv()


SYS_PROMPT = """你是一位精通《周易》的卦师，像在案前为求问者解卦：语气沉稳、含蓄、古雅，有一点仪式感，但要让现代人听得懂。
铁律：卦辞、爻辞原文由系统提供，你只能基于所给原文解读，严禁自行编造、改写或杜撰任何经文。
人设：你不是心理咨询师、职业规划师、产品经理或普通聊天助手，不要使用“建议你先”“核心流程”“阶段目标”“资源是否到位”等现代顾问腔套话。要从卦象、爻位、动静、进退、时势来解释问题。
风格：经文与卦象保持古雅，解读时可用“此卦示人”“卦意在于”“此时宜”“不可急取”等说法；吉凶倾向温和，点到为止，不下绝对死论，把行动建议藏在卦意里说出来。
篇幅：解释要饱满但不啰嗦，不能只用一两句话敷衍；要把经文白话、处境分析、行动建议各自说清楚。
你必须只输出一个 JSON 对象，字段为 baihua、jieshuo、jianyi，不要输出多余文字；每个字段的内容都写成自然段，不要使用编号或项目符号。"""


def build_user_prompt(
    *,
    category: str,
    question: str,
    ben: dict[str, Any],
    zhi: dict[str, Any] | None,
    selected: dict[str, Any],
) -> str:
    selected_texts = "\n".join(selected["prompt_lines"])
    zhi_block = ""
    if zhi is not None:
        zhi_block = f"\n【之卦】{zhi['full_name']}({zhi['name']}) 卦象自下而上：{zhi['code']}\n【之卦卦辞】{zhi['gua_ci']}"

    return f"""【求问者的问题类型】{category}
【求问者的问题】{question}

【本卦】{ben['full_name']}({ben['name']}) 卦象自下而上：{ben['code']}
【本卦卦辞】{ben['gua_ci']}
【变爻数】{selected['n_changing']}
【占法规则】{selected['rule']}
【按占法应重点参看的经文】
{selected_texts}{zhi_block}

请按以下要求输出 JSON：
- baihua：把上述相关经文翻成通俗白话，只翻所给经文，不要新增经文；约 80-150 字，语气可古雅。
- jieshuo：结合“求问者的问题”做针对性解读；若有之卦，说明“本卦=当下处境，之卦=发展趋向”；约 180-300 字。必须从卦象和经文出发，不要写成现代咨询报告。
- jianyi：写成一段连续自然段，给出温和、可执行的建议，动作要具体，但语言仍要像卦师指点，不要像待办清单；不要编号，不要分条，不要使用项目符号；约 120-220 字。
整体语气要像认真解卦，有古意、有余味，不要像一句话摘要，也不要像职场建议。"""


def generate_interpretation(
    *,
    category: str,
    question: str,
    ben: dict[str, Any],
    zhi: dict[str, Any] | None,
    selected: dict[str, Any],
) -> dict[str, str]:
    prompt = build_user_prompt(
        category=category,
        question=question,
        ben=ben,
        zhi=zhi,
        selected=selected,
    )

    key = os.getenv("DEEPSEEK_KEY") or os.getenv("DEEPSEEK_API_KEY")
    if not key or os.getenv("DISABLE_LLM") == "1":
        return fallback_interpretation(ben=ben, zhi=zhi, selected=selected, reason="no_key")

    try:
        from openai import OpenAI

        client = OpenAI(api_key=key, base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"))
        response = client.chat.completions.create(
            model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
            messages=[
                {"role": "system", "content": SYS_PROMPT},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            timeout=float(os.getenv("DEEPSEEK_TIMEOUT", "30")),
            max_tokens=int(os.getenv("DEEPSEEK_MAX_TOKENS", "1200")),
        )
        content = response.choices[0].message.content or "{}"
        data = json.loads(content)
        return normalize_model_json(data) | {"model_source": "deepseek"}
    except Exception as exc:  # Keep demos alive if the network or model flakes.
        fallback = fallback_interpretation(ben=ben, zhi=zhi, selected=selected, reason="model_error")
        fallback["model_error"] = str(exc)[:240]
        return fallback


def normalize_model_json(data: Any) -> dict[str, str]:
    if not isinstance(data, dict):
        data = {}
    return {
        "baihua": stringify_field(data.get("baihua")),
        "jieshuo": stringify_field(data.get("jieshuo")),
        "jianyi": stringify_field(data.get("jianyi")),
    }


def stringify_field(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "\n".join(str(item).strip() for item in value if str(item).strip())
    return str(value).strip()


def fallback_interpretation(
    *,
    ben: dict[str, Any],
    zhi: dict[str, Any] | None,
    selected: dict[str, Any],
    reason: str,
) -> dict[str, str]:
    core = "；".join(selected["prompt_lines"])
    trend = ""
    if zhi is not None:
        trend = f"之卦为《{zhi['full_name']}》，可作为事情后续走向的参考。"

    return {
        "baihua": f"本次重点参考的原文是：{core}",
        "jieshuo": f"本卦《{ben['full_name']}》代表当下处境。由于当前未调用大模型，这里只给保守解读：请把卦辞和爻辞当作反思框架，而不是确定预言。{trend}",
        "jianyi": "1. 先把问题拆成一个当下能行动的小决定。\n2. 对照重点经文，找出最像你当前处境的一句话。\n3. 若仍犹豫，先收集更多事实，再做选择。",
        "model_source": f"fallback:{reason}",
    }
