"""
LLM 导读生成：读取 Markdown 系统提示词，通过 OpenAI 兼容接口为每个项目生成中文导读。

输出格式约定（页面渲染依赖这三个标签，修改提示词时务必保留）：

    【项目背景】……
    【核心介绍】……
    【关键特性】
    - **关键词**：……
    - **关键词**：……
"""

import hashlib
import re
from pathlib import Path

from cache_manager import cache_summary, get_cached_summary
from llm_client import LLMClient, LLMError

# 系统提示词文件位于仓库根目录 prompts/ 下
PROMPT_FILE = Path(__file__).resolve().parent.parent / "prompts" / "summary_system.md"
REQUIRED_LABELS = ("【项目背景】", "【核心介绍】", "【关键特性】")
# 返回内容格式不合格时的重试次数（网络类错误由 LLMClient 内部重试，不在此重复）
FORMAT_RETRIES = 2

_client = None
_system_prompt = None
_prompt_hash = None


def _get_client():
    global _client
    if _client is None:
        _client = LLMClient()
    return _client


def _load_system_prompt():
    """读取系统提示词并计算哈希。哈希写入缓存条目，提示词一变旧缓存即失效。"""
    global _system_prompt, _prompt_hash
    if _system_prompt is None:
        if not PROMPT_FILE.is_file():
            raise LLMError(f"系统提示词文件不存在: {PROMPT_FILE}")
        _system_prompt = PROMPT_FILE.read_text(encoding="utf-8").strip()
        _prompt_hash = hashlib.sha256(_system_prompt.encode("utf-8")).hexdigest()[:12]
    return _system_prompt, _prompt_hash


def llm_status():
    """供入口程序启动时提示一次。返回 (是否已配置, 说明文字)。"""
    client = _get_client()
    missing = client.missing_config()
    if missing:
        return False, f"LLM 未配置（缺少环境变量 {', '.join(missing)}），日报将只包含项目原始描述。"
    return True, f"LLM 就绪：model={client.model}，base_url={client.base_url}"


def clean_md_to_html(text):
    """
    处理 AI 可能返回的 Markdown 加粗格式为微信识别的 HTML
    
    Args:
        text (str): 包含Markdown格式的文本
    
    Returns:
        str: 转换后的HTML格式文本
    """
    # 处理 **加粗** 为 <strong>加粗</strong>
    text = re.sub(r'\*\*(.*?)\*\*', r'<strong style="color:#000;">\1</strong>', text)
    # 处理【标题】为加粗
    text = text.replace('【项目背景】', '<strong style="color:#1a1a1a;">【项目背景】</strong>')
    text = text.replace('【核心介绍】', '<strong style="color:#1a1a1a;">【核心介绍】</strong>')
    text = text.replace('【关键特性】', '<strong style="color:#1a1a1a;">【关键特性】</strong>')
    return text


def normalize_summary(text):
    """去掉模型可能附带的代码块围栏和首尾空白，只保留正文。"""
    text = (text or "").strip()
    fenced = re.fullmatch(r"```[a-zA-Z]*\s*(.*?)\n?```", text, flags=re.S)
    if fenced:
        text = fenced.group(1).strip()
    return text


def validate_summary(text):
    """三段标签齐全且顺序正确才算合格。"""
    positions = [text.find(label) for label in REQUIRED_LABELS]
    if any(pos < 0 for pos in positions):
        return False
    return positions == sorted(positions)


def build_user_message(p):
    """把项目字段拼成系统提示词中约定的输入格式。"""
    return "\n".join([
        f"name: {p.get('name', '')}",
        f"description: {p.get('desc') or '(无)'}",
        f"language: {p.get('language') or '(未知)'}",
        f"stars: {p.get('total_stars') or '0'}",
    ])


def fallback_summary(p):
    """LLM 不可用时的兜底文案。只用于本次展示，不写入缓存。"""
    desc = (p.get("desc") or "").strip()
    return "\n".join([
        f"【项目背景】{desc}" if desc else "【项目背景】暂无项目描述。",
        "【核心介绍】本次未能生成 AI 导读，请点击下方链接查看项目详情。",
        "【关键特性】",
        "- 暂无",
    ])


def get_rich_summary(p):
    """
    返回项目导读。优先取缓存，其次调用 LLM；失败时返回兜底文案且不写缓存。
    """
    system_prompt, prompt_hash = _load_system_prompt()

    cached = get_cached_summary(p["name"], prompt_hash)
    if cached:
        print(f"使用缓存的摘要: {p['name']}")
        return cached

    client = _get_client()
    print(f"调用LLM生成摘要: {p['name']}")
    summary = None
    reason = None
    for _ in range(FORMAT_RETRIES):
        try:
            raw = client.chat(system_prompt, build_user_message(p))
        except LLMError as e:
            # 网络 / 鉴权类错误已在 LLMClient 内部重试过，不再重复
            reason = e
            break
        summary = normalize_summary(raw)
        if validate_summary(summary):
            break
        reason = "返回内容不符合【项目背景 / 核心介绍 / 关键特性】格式"
        summary = None

    if summary is None:
        print(f"LLM 摘要生成失败，使用兜底文案: {p['name']}（{reason}）")
        return fallback_summary(p)

    cache_summary(p["name"], summary, prompt_hash)
    return summary
