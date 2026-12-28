# -*- coding: utf-8 -*-
"""
AI 每日晨报生成器
- 自动聚合多个公开 RSS 源（Google News / 量子位 / IT之家 / cnBeta / 爱范儿 / TechCrunch / The Verge）
- 免费、无需 API Key，全部使用 Python 标准库
- 自动去重、按时间过滤、按主题分类
- 生成可直接在浏览器打开的 HTML 晨报
用法: python ai_daily_report.py [--days N]
"""

import html
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

# ---------------- 配置 ----------------

# (来源名, RSS地址, 格式 rss/atom, 过滤模式 all=全收 / ai=只收AI相关标题)
FEEDS = [
    # 官方一手
    ("OpenAI 官方", "https://openai.com/news/rss.xml", "rss", "all"),
    ("Google DeepMind", "https://deepmind.google/blog/rss.xml", "rss", "all"),
    # 中文 AI 垂直与科技媒体
    ("量子位", "https://www.qbitai.com/feed", "rss", "all"),
    ("新智元", "https://www.aiera.com.cn/feed/", "rss", "all"),
    ("雷峰网", "https://www.leiphone.com/feed", "rss", "ai"),
    ("IT之家", "https://www.ithome.com/rss/", "rss", "ai"),
    ("cnBeta", "https://www.cnbeta.com.tw/backend.php", "rss", "ai"),
    ("爱范儿", "https://www.ifanr.com/feed", "rss", "ai"),
    ("InfoQ", "https://www.infoq.cn/feed", "rss", "ai"),
    ("开源中国", "https://www.oschina.net/news/rss", "rss", "ai"),
    ("钛媒体", "https://www.tmtpost.com/rss.xml", "rss", "ai"),
    ("Google新闻", "https://news.google.com/rss/search?q=" +
     urllib.parse.quote("人工智能 OR 大模型 OR OpenAI OR 生成式AI OR AI芯片 OR AI智能体") +
     "&hl=zh-CN&gl=CN&ceid=CN:zh-Hans", "rss", "all"),
    # 海外 AI 垂直与一线科技媒体
    ("TechCrunch", "https://techcrunch.com/category/artificial-intelligence/feed/",
     "rss", "all"),
    ("The Verge", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
     "atom", "all"),
    ("MIT Technology Review",
     "https://www.technologyreview.com/topic/artificial-intelligence/feed/", "rss", "all"),
    ("Ars Technica", "https://arstechnica.com/ai/feed/", "rss", "all"),
    ("The Decoder", "https://the-decoder.com/feed/", "rss", "all"),
    ("MarkTechPost", "https://www.marktechpost.com/feed/", "rss", "all"),
    ("Wired", "https://www.wired.com/feed/tag/ai/latest/rss", "rss", "all"),
]

# 来源权威性加分：官方一手 +4，AI 垂直/深度媒体 +2
SOURCE_AUTHORITY = {
    "OpenAI 官方": 4,
    "Google DeepMind": 4,
    "量子位": 2,
    "新智元": 2,
    "雷峰网": 2,
    "MIT Technology Review": 2,
    "Ars Technica": 2,
    "The Decoder": 2,
    "MarkTechPost": 2,
}

# AI 标题关键词（用于过滤综合科技源）
AI_KEYWORDS = [
    "a.i.", "人工智能", "大模型", "aigc", "生成式", "智能体", "agent",
    "llm", "openai", "chatgpt", "gpt", "deepseek", "copilot", "gemini",
    "claude", "anthropic", "英伟达", "nvidia", "芯片", "算力", "数据中心",
    "机器学习", "深度学习", "多模态", "智能驾驶", "自动驾驶", "open-weight",
    "foundation model", "reasoning model", "ai助手", "ai 助手",
]

# 新闻时效（小时）：只保留最近 24 小时内的新闻
HOURS_BACK = 24
# 每个来源最多保留条数
MAX_PER_FEED = 10
# 最终晨报最多展示条数（克制数量，保证每个板块都有代表性内容）
MAX_TOTAL = 24
# 入选最低分；不足 24 条时允许留空，不用低分新闻凑数
MIN_SCORE = 5
# 单一来源最多入选 3 条，英文新闻最多 6 条
MAX_PER_SOURCE_FINAL = 3
MAX_ENGLISH = 6
ENGLISH_MIN_SCORE = 10

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE_DIR, "reports")

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

# 分类按“先识别强主题，再归入产品与行业”的顺序匹配
CATEGORIES = [
    ("政策与安全", ["政策", "监管", "法规", "立法", "合规", "法案", "禁令",
                    "出口管制", "起诉", "诉讼", "lawsuit", "版权", "copyright",
                    "隐私", "privacy", "安全", "漏洞", "恶意", "欺诈", "审查",
                    "deepfake", "深度伪造"]),
    ("算力与芯片", ["芯片", "算力", "数据中心", "晶圆", "制程", "gpu", "hbm",
                    "英伟达", "nvidia", "amd", "intel", "英特尔", "台积电", "tsmc",
                    "半导体", "服务器", "云计算", "超算", "data center", "chip",
                    "semiconductor", "blackwell", "rubin"]),
    ("模型与前沿", ["大模型", "模型", "llm", "open-weight", "foundation model",
                    "frontier model", "开源权重", "论文", "研究", "benchmark", "基准",
                    "训练", "推理", "多模态", "llama", "qwen", "通义千问", "mistral",
                    "sora", "deepseek-v", "gpt-", "gemini 3", "gemini 4",
                    "opus", "sonnet"]),
    ("公司与资本", ["融资", "投资", "收购", "并购", "ipo", "上市", "招股", "估值",
                    "财报", "营收", "利润", "亏损", "市值", "股价", "裁员", "辞职",
                    "离职", " ceo", "战略合作", "funding", "raised", "acquisition",
                    "public debut", "earnings", "revenue"]),
    ("AI 产品与智能体", ["智能体", "agent", "助手", "copilot", "chatgpt", "app",
                        "应用", "产品", "功能", "上线", "公测", "发布", "推出", "更新",
                        "编程", "coding", "工作流", "浏览器", "搜索", "办公", "客服"]),
    ("AI 行业与落地", ["落地", "行业", "制造", "医疗", "教育", "金融", "零售",
                      "汽车", "能源", "农业", "合作", "部署", "采用", "生态",
                      "智驾", "自动驾驶"]),
]
DEFAULT_CATEGORY = "AI 行业与落地"

# 每日 24 条的板块基础配额；缺额由其他板块的高分新闻递补
CATEGORY_QUOTAS = {
    "模型与前沿": 5,
    "AI 产品与智能体": 4,
    "算力与芯片": 4,
    "公司与资本": 5,
    "政策与安全": 4,
    "AI 行业与落地": 2,
}

# ---------------- 重磅评分 ----------------

# 行业重要玩家：单条新闻的大厂光环最多 +3，避免普通大厂新闻霸榜
BIG_NAMES = [
    "openai", "chatgpt", "gpt", "sora", "谷歌", "google", "gemini", "deepmind",
    "微软", "microsoft", "copilot", "苹果", "apple", "英伟达", "nvidia", "meta",
    "deepseek", "anthropic", "claude", "xai", "grok", "马斯克", "musk",
    "特斯拉", "tesla", "亚马逊", "amazon", "华为", "阿里", "腾讯", "字节",
    "百度", "小米", "台积电", "tsmc", "amd", "intel", "英特尔", "高通",
    "奥特曼", "altman", "黄仁勋", "扎克伯格", "月之暗面", "kimi", "智谱",
    "minimax", "mistral", "cohere", "hugging face",
]

# 事件分量：突出模型、资本、政策和算力，普通更新/量产不再获得高分
HOT_KEYWORDS = [
    ("新模型", 5), ("基础模型", 5), ("frontier model", 5),
    ("开源权重", 6), ("open-weight", 5), ("开源", 4), ("突破", 4),
    ("首次", 3), ("论文", 3), ("研究", 2), ("benchmark", 2), ("基准", 2),
    ("发布", 3), ("推出", 2), ("上线", 1), ("公测", 1),
    ("融资", 2), ("收购", 5), ("并购", 5), ("上市", 5), ("ipo", 5),
    ("招股", 5), ("估值", 3), ("亿美元", 4), ("亿元", 2), ("万亿", 4),
    ("政策", 3), ("监管", 4), ("法规", 4), ("立法", 5), ("法案", 5),
    ("禁令", 4), ("出口管制", 5), ("起诉", 4), ("诉讼", 4),
    ("版权", 3), ("隐私", 3), ("泄露", 4), ("安全事件", 4),
    ("辞职", 3), ("离职", 3), ("裁员", 4), (" ceo", 1),
    ("宕机", 3), ("中断", 3), ("事故", 4), ("警告", 2),
    ("量产", 1), ("交付", 1), ("订单", 1), ("落地", 1),
]

PROMOTION_KEYWORDS = [
    "优惠", "降价", "促销", "国补", "到手价", "起售价", "京东", "双11",
    "618", "优惠券", "史低", "补贴", "开箱", "上手",
]
RUMOR_KEYWORDS = [
    "据传", "传闻", "消息称", "爆料", "曝", "或将", "疑似", "被疑",
    "质疑", "涉嫌", "未证实", "reportedly", "rumor", "rumour",
]

# 重磅判定分数线：>= 此分在列表中带「重磅」角标
HOT_THRESHOLD = 8
# 头条区条数
TOP_HEADLINES = 3


def is_roundup_title(title):
    """识别「早报｜」「AI 晨报：」等聚合资讯，避免关键词堆砌抬高排名"""
    compact = clean_text(title).lower().lstrip("【[（( ")
    return bool(re.match(
        r"^(?:ai|人工智能)?\s*(?:早报|晨报|晚报|午报|日报|周报)(?:[｜|:：\s]|$)",
        compact,
    ))


def is_roundup_item(it):
    """识别标题式早报、要闻提示、早报链接和多事件拼接标题"""
    title = clean_text(it["title"])
    if is_roundup_title(title):
        return True
    desc = clean_text(it.get("desc", ""))
    link = it.get("link", "").lower()
    if "要闻提示" in desc[:40] or "/zaobao/" in link:
        return True
    return len(re.findall(r"[；;]", title)) >= 2


def headline_eligible(it):
    """头条只接受已达到重磅线的非合集、非促销、非传闻消息"""
    text = (it["title"] + " " + it.get("desc", "")).lower()
    return (
        it["score"] >= HOT_THRESHOLD
        and it.get("dt") is not None
        and not is_roundup_item(it)
        and not any(kw in text for kw in PROMOTION_KEYWORDS)
        and not any(kw in text for kw in RUMOR_KEYWORDS)
    )


def score_item(it):
    """权威性 + 最强事件 + 独立来源热度 + 时效性，并惩罚低价值内容"""
    text = (it["title"] + " " + it["desc"]).lower()
    name_score = min(3, sum(3 for name in BIG_NAMES if name in text))
    event_score = max((w for kw, w in HOT_KEYWORDS if kw in text), default=0)
    heat_score = min(6, it.get("heat", 0) * 2)
    authority_score = SOURCE_AUTHORITY.get(it["source"], 0)

    freshness_score = 0
    dt = it.get("dt")
    if dt:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - dt).total_seconds() / 3600
        if age_hours <= 6:
            freshness_score = 2
        elif age_hours <= 12:
            freshness_score = 1

    score = (name_score + event_score + heat_score + authority_score
             + freshness_score)
    if is_roundup_item(it):
        score -= 10
    if any(kw in text for kw in PROMOTION_KEYWORDS):
        score -= 10
    if any(kw in text for kw in RUMOR_KEYWORDS):
        score -= 3
    return max(0, score)

# ---------------- 工具函数 ----------------

def clean_text(text):
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()


def norm_title(title):
    t = clean_text(title).lower()
    t = re.sub(r"[^\w\u4e00-\u9fff]", "", t)
    return t


SUMMARY_CUT_MARKERS = (
    "欢迎关注", "微信公众号", "微信公众", "微信号", "点击上方", "点击关注",
    "扫码关注", "阅读原文", "更多精彩", "更多内容请", "（IT之家注",
    "(IT之家注", "【责任编辑", "【本文",
)


def clean_summary(title, desc, limit=150):
    """清理标题重复、媒体尾注和宣传内容，并按语义边界截取摘要"""
    raw_title = clean_text(title)
    summary = clean_text(desc)
    if not summary:
        return ""

    removed_title = False
    if raw_title and summary.startswith(raw_title):
        summary = summary[len(raw_title):].lstrip(" ·•|｜-—–:：")
        removed_title = True
    elif raw_title and norm_title(summary) == norm_title(raw_title):
        return ""

    cut = len(summary)
    for marker in SUMMARY_CUT_MARKERS:
        pos = summary.find(marker)
        if pos >= 0:
            cut = min(cut, pos)
    summary = summary[:cut]
    summary = re.sub(
        r"^(?:(?:IT之家|新浪科技|腾讯新闻|网易科技|澎湃新闻)\s+)?"
        r"\d{1,2}\s*月\s*\d{1,2}\s*日消息[，,]?\s*",
        "", summary,
    )
    summary = re.sub(r"\s+", " ", summary).strip(" ·•|｜-—–")

    # Google News 摘要去掉标题后常只剩媒体名，不作为正文展示
    if removed_title and len(summary) <= 24:
        return ""
    if not summary or (raw_title and norm_title(summary) == norm_title(raw_title)):
        return ""

    sentences = re.findall(r"[^。！？!?；;]+[。！？!?；;]?", summary)
    result = ""
    for sentence in sentences[:2]:
        sentence = sentence.strip()
        if not sentence:
            continue
        if result and len(result) + len(sentence) + 1 > limit:
            break
        if not result and len(sentence) > limit:
            break
        result += (" " if result else "") + sentence
    if not result:
        result = summary
    if len(result) > limit:
        truncated = result[:limit]
        # 英文截取回退到单词边界，避免出现 "wi…" 这类半词
        if (truncated and re.match(r"[A-Za-z]", truncated[-1])
                and re.match(r"[A-Za-z]", result[limit])):
            truncated = re.sub(r"\s+\S*$", "", truncated)
        result = truncated.rstrip("，,；;：:、 ") + "…"
    return result.rstrip(" #")


def strip_source_suffix(title):
    """只去掉 Google News 的 ' - 来源名'，避免误删 GPT-5.x 等型号"""
    return re.sub(r"\s+[-–—]\s+[^\-–—]{1,40}$", "", title).strip()


def parse_date(text):
    if not text:
        return None
    try:
        return parsedate_to_datetime(text)  # RFC822
    except (TypeError, ValueError):
        pass
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))  # ISO8601
    except (TypeError, ValueError):
        return None


def is_ai_related(title):
    text = clean_text(title).lower()
    # 独立单词 AI(如 "AI 芯片") 才计，避免误伤 AirPods 这类含 "ai" 的词
    if re.search(r"(?<![a-z])ai(?![a-z])", text):
        return True
    return any(kw in text for kw in AI_KEYWORDS)


def classify(title, desc):
    text = (clean_text(title) + " " + clean_text(desc)).lower()
    for cat, kws in CATEGORIES:
        for kw in kws:
            if kw in text:
                return cat
    return DEFAULT_CATEGORY


# ---------------- 抓取 ----------------

def fetch_feed(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


def parse_feed(xml_data, kind):
    """解析 RSS/Atom，对媒体源的非法 UTF-8 字节和未转义 & 做容错"""
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        text = xml_data.decode("utf-8", errors="replace")
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
        text = re.sub(
            r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)",
            "&amp;", text,
        )
        root = ET.fromstring(text)
    if kind == "atom":
        ns = {"a": "http://www.w3.org/2005/Atom"}
        out = []
        for node in root.findall("a:entry", ns):
            title = clean_text(node.findtext("a:title", "", ns))
            link = ""
            for l in node.findall("a:link", ns):
                if l.get("rel") in (None, "alternate"):
                    link = l.get("href", "")
                    break
            desc = clean_text(node.findtext("a:summary", "", ns))
            dt = parse_date(node.findtext("a:updated", "", ns))
            if title and link:
                out.append((title, link, desc, dt))
        return out
    else:
        out = []
        for node in root.iter("item"):
            title = clean_text(node.findtext("title") or "")
            link = clean_text(node.findtext("link") or "")
            desc = clean_text(node.findtext("description") or "")
            dt = parse_date(node.findtext("pubDate") or "")
            if title and link:
                out.append((title, link, desc, dt))
        return out


def title_similarity(a, b):
    """用二字组 Jaccard 相似度判断两条标题是否在说同一件事（中英文都适用）"""
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 1.0
    A = {a[i:i + 2] for i in range(len(a) - 1)}
    B = {b[i:i + 2] for i in range(len(b) - 1)}
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)


# 同一公司发生同一资本/法律事件时，跨语言标题也可合并
TOPIC_ENTITY_GROUPS = [
    ("openai", ("openai", "chatgpt", "gpt", "sora")),
    ("anthropic", ("anthropic", "claude")),
    ("google", ("google", "谷歌", "gemini", "deepmind")),
    ("microsoft", ("microsoft", "微软", "copilot")),
    ("apple", ("apple", "苹果")),
    ("nvidia", ("nvidia", "英伟达")),
    ("meta", ("meta",)),
    ("deepseek", ("deepseek",)),
    ("tesla", ("tesla", "特斯拉")),
    ("宇树", ("宇树",)),
    ("智元", ("智元",)),
]
TOPIC_EVENTS = [
    ("ipo", ("ipo", "上市", "招股", "public debut", "public offering")),
    ("融资", ("融资", "funding", "raised", "raises")),
    ("收购", ("收购", "并购", "acquisition", "acquire")),
    ("诉讼", ("起诉", "诉讼", "sue", "lawsuit")),
]


def topic_keyword_in(text, keyword):
    if re.fullmatch(r"[a-z ]+", keyword):
        return bool(re.search(r"(?<![a-z])" + re.escape(keyword) + r"(?![a-z])", text))
    return keyword in text


def topic_key(title):
    """生成公司+事件指纹；不为普通产品发布做激进合并"""
    text = clean_text(title).lower()
    entity = None
    for canonical, aliases in TOPIC_ENTITY_GROUPS:
        if any(topic_keyword_in(text, alias) for alias in aliases):
            entity = canonical
            break
    if not entity:
        return None
    for event, keywords in TOPIC_EVENTS:
        if any(topic_keyword_in(text, kw) for kw in keywords):
            return entity, event
    return None


MODEL_PATTERNS = [
    r"(?<![a-z])gpt[-\s](?:\d+(?:\.\d+)*|[a-z]+)",
    r"(?<![a-z])(?:opus|sonnet|haiku)\s*\d+(?:\.\d+)*",
    r"(?<![a-z])gemini(?:\s+[a-z]+)?\s*\d+(?:\.\d+)*",
    r"(?<![a-z])deepseek[-\s]?v?\d+(?:\.\d+)*",
    r"(?<![a-z])llama[-\s]?\d+(?:\.\d+)*",
    r"(?<![a-z])qwen[-\s]?\d+(?:\.\d+)*",
    r"(?<![a-z])kimi[-\s]?k?\d+(?:\.\d+)*",
    r"(?<![a-z])grok[-\s]?\d+(?:\.\d+)*",
]


def event_keys(title):
    """具体型号可跨标题合并；普通发布仍不做同公司激进去重"""
    text = clean_text(title).lower()
    keys = set()
    for pattern in MODEL_PATTERNS:
        for match in re.finditer(pattern, text):
            model = re.sub(r"[\s-]+", "", match.group(0))
            keys.add(("model", model))
    topic = topic_key(title)
    if topic:
        keys.add(("topic",) + topic)
    return keys


def is_chinese_title(title):
    return bool(re.search(r"[\u4e00-\u9fff]", title))


def english_allowed(it):
    """英文只保留高分、多源或官方来源的重要事件"""
    return (it["score"] >= ENGLISH_MIN_SCORE or it["heat"] > 0
            or SOURCE_AUTHORITY.get(it["source"]) == 4)


def select_balanced_news(items):
    """板块配额 + 来源上限 + 英文上限，缺额由高分新闻递补"""
    def quality_key(it):
        timestamp = it["dt"].timestamp() if it["dt"] else 0
        return it["score"], timestamp

    def dedup_key(it):
        timestamp = it["dt"].timestamp() if it["dt"] else 0
        # 同一事件优先保留中文报道，再比较评分和时间
        return 1 if is_chinese_title(it["title"]) else 0, it["score"], timestamp

    # 同一具体型号或同一资本/法律事件只保留一篇，热度累加到保留项
    deduped = []
    event_keepers = {}
    for it in sorted(items, key=dedup_key, reverse=True):
        keys = event_keys(it["title"])
        keeper = next((event_keepers[k] for k in keys if k in event_keepers), None)
        if keeper is not None:
            keeper_sources = keeper.setdefault("_sources", {keeper["source"]})
            keeper_sources.update(it.get("_sources", {it["source"]}))
            keeper["heat"] = len(keeper_sources) - 1
            keeper["score"] = score_item(keeper)
            keeper["hot"] = keeper["score"] >= HOT_THRESHOLD
            for key in keys:
                event_keepers.setdefault(key, keeper)
            continue
        for key in keys:
            event_keepers[key] = it
        deduped.append(it)

    groups = {}
    for it in deduped:
        groups.setdefault(it["cat"], []).append(it)

    selected = []
    selected_ids = set()
    source_counts = {}
    english_count = 0

    def try_add(it):
        nonlocal english_count
        if it["score"] < MIN_SCORE:
            return False
        if (id(it) in selected_ids or len(selected) >= MAX_TOTAL
                or source_counts.get(it["source"], 0) >= MAX_PER_SOURCE_FINAL):
            return False
        chinese = is_chinese_title(it["title"])
        if not chinese:
            if english_count >= MAX_ENGLISH or not english_allowed(it):
                return False
            english_count += 1
        selected.append(it)
        selected_ids.add(id(it))
        source_counts[it["source"]] = source_counts.get(it["source"], 0) + 1
        return True

    for cat, quota in CATEGORY_QUOTAS.items():
        group = sorted(groups.get(cat, []), key=quality_key, reverse=True)
        added = 0
        for it in group:
            if added >= quota:
                break
            if try_add(it):
                added += 1

    # 配额没填满时，从剩余高分新闻中补足，仍遵守来源和语言上限
    for it in sorted(deduped, key=quality_key, reverse=True):
        if len(selected) >= MAX_TOTAL:
            break
        try_add(it)

    # 展示仍按时间倒序；头条在渲染时单独按评分排序
    selected.sort(key=lambda x: x["dt"] or datetime.min.replace(tzinfo=timezone.utc),
                  reverse=True)
    return selected


def collect_news():
    cutoff = datetime.now(timezone.utc) - timedelta(hours=HOURS_BACK)
    seen_links = set()
    all_items = []

    for name, url, kind, mode in FEEDS:
        items = None
        for attempt in range(2):
            try:
                items = parse_feed(fetch_feed(url), kind)
                break
            except Exception as e:
                if attempt == 0:
                    time.sleep(0.6)
                    continue
                print(f"  [警告] 源「{name}」抓取失败: {e}")
        if items is None:
            continue
        kept = 0
        for title, link, desc, dt in items:
            if dt is not None and dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if dt is None or dt < cutoff:
                continue
            title = strip_source_suffix(title)
            if mode == "ai" and not is_ai_related(title):
                continue
            ntitle = norm_title(title)
            nlink = link.lower().strip()
            if len(ntitle) < 8:  # 过滤过短/无效标题
                continue
            if nlink and nlink in seen_links:
                continue
            # 模糊去重：与已收录标题高度相似视为同一事件，给原条目热度 +1
            dup = None
            for it in all_items:
                if title_similarity(ntitle, it["_nt"]) >= 0.35:
                    dup = it
                    break
            if dup is not None:
                dup_sources = dup.setdefault("_sources", {dup["source"]})
                dup_sources.add(name)
                dup["heat"] = len(dup_sources) - 1
                continue
            if nlink:
                seen_links.add(nlink)
            all_items.append({"title": title, "link": link, "_nt": ntitle,
                              "desc": clean_summary(title, desc), "dt": dt, "source": name,
                              "heat": 0, "_sources": {name}})
            kept += 1
            if kept >= MAX_PER_FEED:
                break
        print(f"  源「{name}」({kind}): 收录 {kept} 条")
        time.sleep(0.3)

    # 先完成分类与评分，再按板块配额甄选，而不是简单截取最新 24 条
    all_items.sort(key=lambda x: x["dt"] or datetime.min.replace(tzinfo=timezone.utc),
                   reverse=True)
    for it in all_items:
        it["cat"] = classify(it["title"], it["desc"])
        it["score"] = score_item(it)
        it["hot"] = it["score"] >= HOT_THRESHOLD
        del it["_nt"]
    return select_balanced_news(all_items)


# ---------------- HTML 输出 ----------------

def fmt_time(dt):
    if not dt:
        return "时间未知"
    return dt.astimezone().strftime("%m-%d %H:%M")


def news_card(it, idx=0):
    """液态玻璃新闻卡片"""
    title = html.escape(it["title"])
    desc = html.escape(it["desc"])
    desc_html = f'<p class="news-desc">{desc}</p>' if desc else ""
    no_desc = " no-desc" if not desc else ""
    link = html.escape(it["link"], quote=True)
    source = html.escape(it["source"])
    hot = '<span class="hot-label">重磅</span>' if it["hot"] else ""
    return f"""
      <a class="news-card{no_desc}" href="{link}" target="_blank" rel="noopener"
         style="animation-delay:{min(idx * 0.035, 0.45):.3f}s">
        <div class="card-top"><span class="card-index">{idx:02d}</span>{hot}</div>
        <h3 class="news-title">{title}</h3>
        {desc_html}
        <div class="card-link">阅读全文<span>›</span></div>
        <div class="card-bottom">
          <span>{source} · {fmt_time(it["dt"])}</span>
          <span class="score">指数 {it["score"]}</span>
        </div>
      </a>"""


def render_html(news, now):
    weekday = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][now.weekday()]
    ranked = sorted(
        news,
        key=lambda x: (x["score"], x["dt"].timestamp() if x["dt"] else 0),
        reverse=True,
    )
    headlines = [it for it in ranked if headline_eligible(it)][:TOP_HEADLINES]
    headline_ids = {id(it) for it in headlines}
    source_count = len(set(it["source"] for it in news))

    def story_card(it, rank, lead=False):
        title = html.escape(it["title"])
        desc = html.escape(it["desc"])
        desc_html = f'<p class="story-desc">{desc}</p>' if desc else ""
        link = html.escape(it["link"], quote=True)
        source = html.escape(it["source"])
        heat = f' · {it["heat"] + 1} 篇相关报道' if it["heat"] else ""
        cls = "lead-story" if lead else "side-story"
        return f"""
        <a class="{cls}" href="{link}" target="_blank" rel="noopener"
           style="animation-delay:{rank * 0.08:.2f}s">
          <div class="story-top">
            <span class="story-rank">TOP {rank:02d}</span>
            <span class="story-score">重磅指数 {it["score"]}</span>
          </div>
          <h3 class="story-title">{title}</h3>
          {desc_html}
          <div class="story-footer">
            <span>{source} · {fmt_time(it["dt"])}{heat}</span>
            <span class="round-arrow">↗</span>
          </div>
        </a>"""

    headline_section = ""
    if headlines:
        lead = story_card(headlines[0], 1, lead=True)
        sides = "".join(story_card(it, i)
                        for i, it in enumerate(headlines[1:], 2))
        single = " single" if len(headlines) == 1 else ""
        headline_section = f"""
    <section class="headlines-section" id="headlines">
      <div class="section-heading">
        <div><div class="section-kicker">EDITOR'S PICK</div><h2>今日头条。</h2></div>
        <p>从 {len(news)} 条资讯中自动甄选</p>
      </div>
      <div class="spotlight{single}">
        {lead}
        <div class="side-stories">{sides}</div>
      </div>
    </section>"""

    # 头条不重复出现，其余按 AI 大事分类展示
    cats = {}
    for it in news:
        if id(it) not in headline_ids:
            cats.setdefault(it["cat"], []).append(it)

    section_meta = {
        "模型与前沿": ("MODELS & FRONTIER", "models"),
        "AI 产品与智能体": ("PRODUCTS & AGENTS", "products"),
        "算力与芯片": ("COMPUTE & CHIPS", "compute"),
        "公司与资本": ("COMPANIES & CAPITAL", "capital"),
        "政策与安全": ("POLICY & SAFETY", "policy"),
        "AI 行业与落地": ("INDUSTRY & ADOPTION", "industry"),
    }
    sections = []
    idx = 0
    for cat in CATEGORY_QUOTAS:
        if cat not in cats:
            continue
        cards = []
        for it in cats[cat]:
            idx += 1
            cards.append(news_card(it, idx))
        english_label, anchor = section_meta[cat]
        sections.append(f"""
    <section class="news-section" id="{anchor}">
      <div class="section-heading">
        <div><div class="section-kicker">{english_label}</div><h2>{cat}。</h2></div>
        <p>{len(cats[cat])} 条更新</p>
      </div>
      <div class="news-grid">{"".join(cards)}</div>
    </section>""")

    body = "".join(sections)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="theme-color" content="#edf0f5">
<title>AI 晨报 · {now.strftime("%Y-%m-%d")}</title>
<style>
  :root {{
    --ink: #1d1d1f;
    --muted: #6e6e73;
    --blue: #06c;
    --glass-border: rgba(255,255,255,.76);
  }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{
    min-height: 100vh; overflow-x: hidden;
    font-family: "SF Pro Display", "SF Pro Icons", "Helvetica Neue",
                 Helvetica, "PingFang SC", "Microsoft YaHei", Arial, sans-serif;
    background: #edf0f5; color: var(--ink);
    -webkit-font-smoothing: antialiased;
    text-rendering: optimizeLegibility;
  }}
  a {{ text-decoration: none; color: inherit; }}
  a:focus-visible {{ outline: 3px solid rgba(0,113,227,.35); outline-offset: 4px; }}

  /* 环境光：让透明玻璃有真实的背景层次 */
  .ambient {{
    position: fixed; inset: 0; z-index: -1; overflow: hidden;
    background: linear-gradient(180deg, #f7f8fb 0%, #edf0f5 55%, #e9edf3 100%);
  }}
  .orb {{
    position: absolute; display: block; border-radius: 50%;
    filter: blur(90px); opacity: .5; will-change: transform;
  }}
  .orb-one {{
    width: 520px; height: 520px; left: -150px; top: -130px;
    background: rgba(151,195,255,.72);
    animation: drift-one 22s ease-in-out infinite alternate;
  }}
  .orb-two {{
    width: 460px; height: 460px; right: -100px; top: 12%;
    background: rgba(211,186,255,.58);
    animation: drift-two 26s ease-in-out infinite alternate;
  }}
  .orb-three {{
    width: 560px; height: 560px; left: 34%; top: 64%;
    background: rgba(157,226,215,.42);
    animation: drift-one 30s ease-in-out infinite alternate-reverse;
  }}

  /* 悬浮式液态玻璃导航 */
  .nav-shell {{
    position: fixed; top: 14px; left: 50%; transform: translateX(-50%);
    width: min(1120px, calc(100% - 32px)); z-index: 100;
  }}
  .nav-glass {{
    height: 54px; padding: 0 16px; border-radius: 18px;
    display: flex; align-items: center; justify-content: space-between;
    background: linear-gradient(135deg, rgba(255,255,255,.7), rgba(250,250,252,.42));
    border: 1px solid rgba(255,255,255,.78);
    box-shadow: 0 10px 34px rgba(31,41,55,.09), inset 0 1px 0 rgba(255,255,255,.9);
    backdrop-filter: blur(28px) saturate(180%);
    -webkit-backdrop-filter: blur(28px) saturate(180%);
    transition: background .35s, border-color .35s, box-shadow .35s, color .35s;
  }}
  .brand {{ display: flex; align-items: center; gap: 9px; font-size: 14px; font-weight: 650; }}
  .brand-mark {{
    width: 29px; height: 29px; border-radius: 9px; display: grid; place-items: center;
    background: #1d1d1f; color: #fff; font-size: 10px; letter-spacing: -.02em;
    box-shadow: inset 0 1px 0 rgba(255,255,255,.18);
    transition: background .35s, color .35s;
  }}
  .nav-links {{ display: flex; align-items: center; gap: 4px; }}
  .nav-links a {{
    padding: 7px 13px; border-radius: 10px; font-size: 12px; color: #515154;
    transition: background .25s, color .25s;
  }}
  .nav-links a:hover {{ background: rgba(255,255,255,.62); color: #1d1d1f; }}
  .nav-date {{ font-size: 11px; color: #5e5e62; font-variant-numeric: tabular-nums; transition: color .35s; }}
  /* Dock 经过深色内容时自动反转，保证日期与星期始终清晰 */
  .nav-glass.on-dark {{
    color: #f5f5f7;
    background: linear-gradient(135deg, rgba(22,24,29,.86), rgba(34,37,44,.72));
    border-color: rgba(255,255,255,.16);
    box-shadow: 0 10px 34px rgba(0,0,0,.24), inset 0 1px 0 rgba(255,255,255,.12);
  }}
  .nav-glass.on-dark .brand-mark {{ background: #f5f5f7; color: #1d1d1f; }}
  .nav-glass.on-dark .nav-date {{ color: #d2d2d7; }}
  .nav-glass.on-dark .nav-links a {{ color: #d2d2d7; }}
  .nav-glass.on-dark .nav-links a:hover {{ background: rgba(255,255,255,.12); color: #fff; }}

  .page {{ max-width: 1180px; margin: 0 auto; padding: 0 28px; }}
  .hero {{
    min-height: 520px; padding: 140px 0 64px;
    display: grid; grid-template-columns: minmax(0,1.35fr) minmax(300px,.65fr);
    gap: 48px; align-items: center;
  }}
  .eyebrow {{
    display: flex; align-items: center; gap: 8px;
    font-size: 11px; font-weight: 650; letter-spacing: .17em; color: #6e6e73;
  }}
  .status-dot {{
    width: 6px; height: 6px; border-radius: 50%; background: #30d158;
    box-shadow: 0 0 0 4px rgba(48,209,88,.1);
  }}
  .hero h1 {{
    margin-top: 22px; font-size: clamp(64px, 9vw, 112px); font-weight: 700;
    letter-spacing: -.065em; line-height: .94;
  }}
  .hero-period {{ color: #0071e3; }}
  .hero-copy > p {{
    margin-top: 28px; font-size: clamp(22px, 2.5vw, 30px);
    line-height: 1.35; letter-spacing: -.025em; color: var(--muted);
  }}
  .glass {{
    background: linear-gradient(135deg, rgba(255,255,255,.64), rgba(255,255,255,.32));
    border: 1px solid var(--glass-border);
    box-shadow: 0 20px 50px rgba(31,41,55,.08), inset 0 1px 0 rgba(255,255,255,.9);
    backdrop-filter: blur(26px) saturate(170%);
    -webkit-backdrop-filter: blur(26px) saturate(170%);
  }}
  .brief-panel {{ position: relative; border-radius: 30px; padding: 30px; overflow: hidden; }}
  .brief-panel::before {{
    content: ""; position: absolute; top: 0; left: 28px; right: 28px; height: 1px;
    background: linear-gradient(90deg, transparent, #fff, transparent);
  }}
  .brief-label {{ font-size: 10px; font-weight: 650; letter-spacing: .16em; color: #86868b; }}
  .brief-date {{ margin-top: 12px; font-size: 22px; font-weight: 600; letter-spacing: -.02em; }}
  .brief-stats {{
    display: grid; grid-template-columns: repeat(3,1fr); gap: 12px;
    margin-top: 26px; padding: 22px 0;
    border-top: 1px solid rgba(0,0,0,.06); border-bottom: 1px solid rgba(0,0,0,.06);
  }}
  .stat strong {{
    display: block; font-size: 30px; font-weight: 650; letter-spacing: -.04em;
    font-variant-numeric: tabular-nums;
  }}
  .stat span {{ display: block; margin-top: 4px; font-size: 11px; color: #86868b; }}
  .brief-foot {{
    display: flex; align-items: center; gap: 8px; margin-top: 18px;
    font-size: 11px; color: #6e6e73;
  }}

  /* 统一的编辑式标题节奏 */
  .section-heading {{
    display: flex; align-items: flex-end; justify-content: space-between;
    gap: 24px; margin-bottom: 24px;
  }}
  .section-kicker {{
    margin-bottom: 8px; font-size: 10px; font-weight: 650;
    letter-spacing: .17em; color: #86868b;
  }}
  .section-heading h2 {{
    font-size: clamp(32px, 4vw, 46px); font-weight: 700;
    letter-spacing: -.04em; line-height: 1.08;
  }}
  .section-heading > p {{ padding-bottom: 6px; font-size: 12px; color: #86868b; }}
  .headlines-section {{ padding: 24px 0 72px; scroll-margin-top: 90px; }}
  .spotlight {{
    display: grid; grid-template-columns: minmax(0,1.35fr) minmax(320px,.65fr); gap: 18px;
  }}
  .spotlight.single {{ grid-template-columns: 1fr; }}
  .spotlight.single .side-stories {{ display: none; }}

  /* 头条：深色玻璃主舞台 + 双透明侧卡 */
  .lead-story, .side-story {{
    position: relative; display: flex; flex-direction: column; overflow: hidden;
    animation: rise .7s cubic-bezier(.22,.68,0,1) both;
    transition: transform .35s cubic-bezier(.22,.68,0,1), box-shadow .35s;
  }}
  .lead-story {{
    min-height: 500px; padding: 38px; border-radius: 34px; color: #f5f5f7;
    background:
      radial-gradient(circle at 85% 10%, rgba(75,112,180,.48), transparent 42%),
      linear-gradient(145deg, #090b10 0%, #1b202b 65%, #10141c 100%);
    border: 1px solid rgba(255,255,255,.12);
    box-shadow: 0 28px 70px rgba(15,23,42,.2), inset 0 1px 0 rgba(255,255,255,.12);
  }}
  .lead-story::before {{
    content: ""; position: absolute; width: 360px; height: 360px;
    right: -120px; bottom: -160px; border-radius: 50%;
    background: rgba(85,160,255,.24); filter: blur(50px);
  }}
  .lead-story::after, .side-story::after, .news-card::after {{
    content: ""; position: absolute; top: 0; left: 12%; right: 12%; height: 1px;
    background: linear-gradient(90deg, transparent, rgba(255,255,255,.9), transparent);
    pointer-events: none;
  }}
  .story-top {{ position: relative; display: flex; align-items: center; justify-content: space-between; }}
  .story-rank {{ font-size: 11px; font-weight: 650; letter-spacing: .16em; color: #ffd60a; }}
  .story-score {{ font-size: 11px; color: #86868b; font-variant-numeric: tabular-nums; }}
  .story-title {{ position: relative; font-weight: 650; }}
  .lead-story .story-title {{
    max-width: 680px; margin-top: 70px; font-size: clamp(32px, 4.2vw, 50px);
    line-height: 1.16; letter-spacing: -.035em;
  }}
  .story-desc {{
    position: relative; margin-top: 18px; font-size: 15px; line-height: 1.7; color: #a1a1a6;
    display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;
  }}
  .story-footer {{
    position: relative; margin-top: auto; padding-top: 36px;
    display: flex; align-items: center; justify-content: space-between; gap: 16px;
    font-size: 11px; line-height: 1.5; color: #86868b;
  }}
  .round-arrow {{
    flex: 0 0 auto; width: 42px; height: 42px; border-radius: 50%;
    display: grid; place-items: center; font-size: 20px; color: #fff;
    background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.14);
    transition: transform .3s, background .3s, color .3s;
  }}
  .lead-story:hover {{ transform: translateY(-4px); box-shadow: 0 34px 80px rgba(15,23,42,.28); }}
  .lead-story:hover .round-arrow {{ transform: translate(2px,-2px); background: #fff; color: #1d1d1f; }}
  .side-stories {{ display: grid; grid-template-rows: repeat(2,minmax(0,1fr)); gap: 18px; }}
  .side-story {{
    padding: 28px; border-radius: 28px;
    background: linear-gradient(135deg, rgba(255,255,255,.72), rgba(255,255,255,.4));
    border: 1px solid rgba(255,255,255,.8);
    box-shadow: 0 14px 38px rgba(31,41,55,.07), inset 0 1px 0 rgba(255,255,255,.9);
    backdrop-filter: blur(24px) saturate(170%);
    -webkit-backdrop-filter: blur(24px) saturate(170%);
  }}
  .side-story .story-rank {{ color: #b64400; }}
  .side-story .story-title {{
    margin-top: 28px; font-size: 22px; line-height: 1.35; letter-spacing: -.02em;
  }}
  .side-story .story-desc {{
    margin-top: 12px; font-size: 13px; color: var(--muted); -webkit-line-clamp: 2;
  }}
  .side-story .story-footer {{ padding-top: 20px; }}
  .side-story .round-arrow {{
    width: 34px; height: 34px; font-size: 16px; color: #1d1d1f;
    background: rgba(255,255,255,.55); border-color: rgba(0,0,0,.05);
  }}
  .side-story:hover {{ transform: translateY(-4px); box-shadow: 0 22px 48px rgba(31,41,55,.12); }}

  /* 三列新闻流：轻量透明、清晰扫描 */
  /* 三列新闻流：轻量透明、清晰扫描 */
  .news-section {{ margin-bottom: 72px; scroll-margin-top: 90px; }}
  .news-grid {{ display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 16px; }}
  .news-card {{
    position: relative; display: flex; flex-direction: column; min-height: 285px;
    padding: 25px 26px 22px; border-radius: 24px; overflow: hidden;
    background: linear-gradient(145deg, rgba(255,255,255,.64), rgba(255,255,255,.34));
    border: 1px solid var(--glass-border);
    box-shadow: 0 12px 36px rgba(31,41,55,.06), inset 0 1px 0 rgba(255,255,255,.88);
    backdrop-filter: blur(24px) saturate(160%);
    -webkit-backdrop-filter: blur(24px) saturate(160%);
    animation: rise .65s cubic-bezier(.22,.68,0,1) both;
    transition: transform .3s cubic-bezier(.22,.68,0,1), box-shadow .3s, border-color .3s;
  }}
  .news-card.no-desc {{ min-height: 220px; }}
  .news-card:hover {{
    transform: translateY(-4px); border-color: #fff;
    box-shadow: 0 20px 46px rgba(31,41,55,.12), inset 0 1px 0 #fff;
  }}
  .card-top {{ display: flex; align-items: center; justify-content: space-between; min-height: 20px; }}
  .card-index {{
    font-size: 11px; letter-spacing: .12em; color: #a1a1a6; font-variant-numeric: tabular-nums;
  }}
  .hot-label {{
    padding: 4px 9px; border-radius: 999px; font-size: 10px; font-weight: 650; color: #b64400;
    background: rgba(255,236,210,.6); border: 1px solid rgba(182,68,0,.1);
  }}
  .news-title {{ margin-top: 22px; font-size: 19px; font-weight: 650; line-height: 1.42; letter-spacing: -.015em; }}
  .news-desc {{
    margin-top: 10px; font-size: 13px; line-height: 1.65; color: var(--muted);
    display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;
  }}
  .card-link {{ margin-top: auto; padding-top: 18px; font-size: 14px; color: var(--blue); }}
  .card-link span {{ display: inline-block; margin-left: 4px; transition: transform .25s; }}
  .news-card:hover .card-link span {{ transform: translateX(3px); }}
  .card-bottom {{
    display: flex; justify-content: space-between; gap: 12px;
    margin-top: 18px; padding-top: 14px; border-top: 1px solid rgba(0,0,0,.055);
    font-size: 10px; line-height: 1.4; color: #86868b;
  }}
  .score {{ flex: 0 0 auto; white-space: nowrap; font-variant-numeric: tabular-nums; }}

  footer {{
    max-width: 1180px; margin: 0 auto; padding: 28px 28px 48px;
    border-top: 1px solid rgba(0,0,0,.08); color: #86868b; font-size: 11px; line-height: 1.8;
  }}
  .footer-row {{ display: flex; justify-content: space-between; gap: 20px; }}

  @keyframes rise {{
    from {{ opacity: 0; transform: translateY(18px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}
  @keyframes drift-one {{
    from {{ transform: translate3d(0,0,0) scale(1); }}
    to {{ transform: translate3d(90px,60px,0) scale(1.12); }}
  }}
  @keyframes drift-two {{
    from {{ transform: translate3d(0,0,0) scale(1.05); }}
    to {{ transform: translate3d(-80px,100px,0) scale(.92); }}
  }}

  @media (max-width: 1024px) {{
    .news-grid {{ grid-template-columns: repeat(2,minmax(0,1fr)); }}
    .hero {{ gap: 28px; }}
  }}
  @media (max-width: 900px) {{
    .hero {{ grid-template-columns: 1fr; min-height: auto; padding-top: 130px; }}
    .spotlight {{ grid-template-columns: 1fr; }}
    .lead-story {{ min-height: 430px; }}
    .side-stories {{ grid-template-columns: repeat(2,minmax(0,1fr)); grid-template-rows: none; }}
  }}
  @media (max-width: 734px) {{
    .page {{ padding: 0 16px; }}
    .nav-shell {{ top: 10px; width: calc(100% - 20px); }}
    .nav-glass {{ height: 50px; padding: 0 13px; }}
    .nav-links {{ display: none; }}
    .hero {{ padding: 112px 0 48px; gap: 36px; }}
    .hero h1 {{ font-size: 64px; }}
    .hero-copy > p {{ font-size: 22px; }}
    .brief-panel {{ padding: 24px; border-radius: 26px; }}
    .section-heading {{ flex-direction: column; align-items: flex-start; gap: 8px; }}
    .section-heading > p {{ padding-bottom: 0; }}
    .headlines-section {{ padding-bottom: 52px; }}
    .lead-story {{ min-height: 440px; padding: 28px; border-radius: 28px; }}
    .lead-story .story-title {{ margin-top: 54px; font-size: 32px; }}
    .side-stories {{ grid-template-columns: 1fr; }}
    .news-grid {{ grid-template-columns: 1fr; }}
    .news-section {{ margin-bottom: 56px; }}
    .news-card {{ min-height: 260px; }}
    footer {{ padding: 24px 20px 40px; }}
    .footer-row {{ flex-direction: column; gap: 4px; }}
  }}
  @media (prefers-reduced-motion: reduce) {{
    *, *::before, *::after {{
      animation: none !important; transition: none !important; scroll-behavior: auto !important;
    }}
  }}
  @supports not (backdrop-filter: blur(20px)) {{
    .nav-glass, .brief-panel, .side-story, .news-card {{ background: rgba(255,255,255,.94); }}
  }}
</style>
</head>
<body id="top">
<div class="ambient" aria-hidden="true">
  <i class="orb orb-one"></i><i class="orb orb-two"></i><i class="orb orb-three"></i>
</div>
<nav class="nav-shell" aria-label="页面导航">
  <div class="nav-glass">
    <a class="brand" href="#top"><span class="brand-mark">AI</span><span>晨报</span></a>
    <div class="nav-links">
      <a href="#headlines">头条</a><a href="#models">模型前沿</a><a href="#compute">算力芯片</a><a href="#news">全部动态</a>
    </div>
    <span class="nav-date">{now.strftime("%m.%d")} · {weekday}</span>
  </div>
</nav>

<main class="page">
  <header class="hero">
    <div class="hero-copy">
      <div class="eyebrow"><span class="status-dot"></span>AI DAILY BRIEF</div>
      <h1>今日 AI<span class="hero-period">。</span></h1>
      <p>模型、算力与产业大事，<br>今天只看重要的。</p>
    </div>
    <aside class="brief-panel glass">
      <div class="brief-label">TODAY AT A GLANCE</div>
      <div class="brief-date">{now.strftime("%Y年%m月%d日")} · {weekday}</div>
      <div class="brief-stats">
        <div class="stat"><strong>{len(news)}</strong><span>精选资讯</span></div>
        <div class="stat"><strong>{len(headlines)}</strong><span>重磅头条</span></div>
        <div class="stat"><strong>{source_count}</strong><span>新闻来源</span></div>
      </div>
      <div class="brief-foot"><span class="status-dot"></span>每日自动聚合与甄选</div>
    </aside>
  </header>
  {headline_section}
  <div id="news"></div>
  {body}
</main>

<footer>
  <div class="footer-row"><span>AI 晨报 · 由 ai_daily_report.py 自动生成</span>
    <span>{now.strftime("%Y-%m-%d %H:%M:%S")}</span></div>
  <div>重磅指数 = 来源权威性 + 事件分量 + 跨源热度 + 时效性 ·
    数据来自 OpenAI / DeepMind 官方及中外 AI、科技媒体公开 RSS</div>
</footer>
<script>
  (() => {{
    const dock = document.querySelector('.nav-glass');
    const darkZones = Array.from(document.querySelectorAll('.lead-story'));
    let ticking = false;

    const updateDockTheme = () => {{
      const top = dock.getBoundingClientRect().top;
      const bottom = dock.getBoundingClientRect().bottom;
      const overDark = darkZones.some(zone => {{
        const rect = zone.getBoundingClientRect();
        return rect.top < bottom - 8 && rect.bottom > top + 8;
      }});
      dock.classList.toggle('on-dark', overDark);
      ticking = false;
    }};

    const requestUpdate = () => {{
      if (!ticking) {{
        ticking = true;
        requestAnimationFrame(updateDockTheme);
      }}
    }};
    window.addEventListener('scroll', requestUpdate, {{ passive: true }});
    window.addEventListener('resize', requestUpdate);
    updateDockTheme();
  }})();
</script>
</body>
</html>"""


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    global HOURS_BACK
    if "--days" in sys.argv:
        try:
            HOURS_BACK = 24 * int(sys.argv[sys.argv.index("--days") + 1])
        except (ValueError, IndexError):
            pass

    now = datetime.now()
    out_path = os.path.join(OUT_DIR, f"AI晨报_{now.strftime('%Y-%m-%d')}.html")
    if "--force" not in sys.argv and os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            existing = f.read()
        if "<strong>0</strong><span>精选资讯</span>" not in existing:
            print(f"今日晨报已存在，跳过生成: {out_path}")
            print("如需重新生成，请加参数 --force")
            return
        print("今日晨报为空（此前抓取失败），重新生成...")

    print(f"=== AI 晨报生成 · {now.strftime('%Y-%m-%d %H:%M:%S')} ===")
    print("开始抓取新闻...")
    news = collect_news()
    # 开机/登录触发时网络可能尚未就绪：全空时等待重试，避免生成空晨报
    for attempt in range(1, 4):
        if news:
            break
        print(f"[警告] 未抓取到任何新闻，60 秒后重试 ({attempt}/3)...")
        time.sleep(60)
        news = collect_news()
    if not news:
        print("[错误] 重试后仍无新闻，保留旧版晨报，不覆盖 latest.html")
        sys.exit(1)
    print(f"共收录 {len(news)} 条新闻")

    os.makedirs(OUT_DIR, exist_ok=True)
    html_out = render_html(news, now)
    latest_path = os.path.join(OUT_DIR, "latest.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_out)
    with open(latest_path, "w", encoding="utf-8") as f:
        f.write(html_out)

    print(f"晨报已生成: {out_path}")
    print(f"快捷入口:   {latest_path}")

    print("\n--- 今日 TOP 10（按重磅指数） ---")
    ranked = sorted(news, key=lambda x: x["score"], reverse=True)
    for i, it in enumerate(ranked[:10], 1):
        hot = "🔥" if it["hot"] else "  "
        heat = f" ×{it['heat'] + 1}报道" if it["heat"] else ""
        print(f"{i:2d}. {hot}[{it['score']:2d}分{heat}] {it['title']}")

    # --open：仅在"新生成"时才打开浏览器（定时任务用，跳过时不打扰）
    if "--open" in sys.argv:
        try:
            os.startfile(latest_path)
            print("已在浏览器中打开晨报")
        except Exception as e:
            print(f"[警告] 打开浏览器失败: {e}")


if __name__ == "__main__":
    main()