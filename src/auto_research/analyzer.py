from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any

from .models import Analysis, Candidate


PAIN_POINT_PATTERNS = {
    "ROAS预估不准": ["roas", "roi", "价值预估", "gmv预估", "prediction", "预估"],
    "付费金额集中回传": ["集中回传", "付费金额", "短窗", "长窗", "6h", "24h", "72h", "7d"],
    "样本稀疏": ["稀疏", "长尾", "冷启动", "sparse", "cold start", "样本不足"],
    "延迟回传": ["延迟回传", "延迟转化", "delayed feedback", "delayed conversion", "delay"],
    "校准偏差": ["校准", "calibration", "偏差", "bias", "isotonic", "platt"],
    "IAA/IAP长期价值": ["iaa", "iap", "ltv", "长期价值", "内购", "广告变现"],
}


def analyze_candidates(
    candidates: list[Candidate],
    config: dict[str, Any],
    today: date | None = None,
    recent_days: int = 90,
) -> list[Analysis]:
    today = today or date.today()
    analyses = [analyze_candidate(item, config, today, recent_days) for item in candidates]
    return sorted(analyses, key=lambda item: item.score, reverse=True)


def analyze_candidate(
    candidate: Candidate,
    config: dict[str, Any],
    today: date,
    recent_days: int,
) -> Analysis:
    text = build_text(candidate)
    lower = text.lower()
    tags = match_topics(lower, config.get("一级主题", {}))
    pain_points = match_pain_points(lower)
    method_signals = match_terms(lower, config.get("方法关键词", []))
    metric_signals = match_terms(lower, config.get("业务指标", []))
    parsed_date = parse_date(candidate.published_at)
    is_recent = parsed_date is None or parsed_date >= today - timedelta(days=recent_days)
    is_key_source = candidate.source in set(config.get("重点来源", []))

    score = compute_score(
        lower=lower,
        tags=tags,
        pain_points=pain_points,
        method_signals=method_signals,
        metric_signals=metric_signals,
        is_key_source=is_key_source,
        is_recent=is_recent,
        candidate=candidate,
    )

    return Analysis(
        candidate=candidate,
        score=round(score, 2),
        tags=tags,
        pain_points=pain_points,
        method_signals=method_signals,
        metrics=metric_signals,
        summary=make_summary(candidate.content or candidate.title),
        core_method=make_core_method(tags, pain_points, method_signals),
        business_value=make_business_value(pain_points, metric_signals),
        offline_reproduction=make_offline_reproduction(pain_points, metric_signals),
        ab_test=make_ab_test(pain_points, metric_signals),
        risks=make_risks(pain_points),
        example=make_example(pain_points, tags),
        is_key_source=is_key_source,
        is_recent=is_recent,
        parsed_date=parsed_date,
    )


def build_text(candidate: Candidate) -> str:
    return " ".join(
        part for part in [candidate.title, candidate.source, candidate.author, candidate.content] if part
    )


def match_topics(lower: str, topics: dict[str, list[str]]) -> list[str]:
    matched: list[str] = []
    for topic, keywords in topics.items():
        if any(keyword.lower() in lower for keyword in keywords):
            matched.append(topic)
    return matched


def match_pain_points(lower: str) -> list[str]:
    matched: list[str] = []
    for pain, keywords in PAIN_POINT_PATTERNS.items():
        if any(keyword.lower() in lower for keyword in keywords):
            matched.append(pain)
    return matched


def match_terms(lower: str, terms: list[str]) -> list[str]:
    return sorted({term for term in terms if term.lower() in lower})


def parse_date(raw: str) -> date | None:
    if not raw:
        return None
    raw = raw.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y%m%d"):
        try:
            return datetime.strptime(raw[:10], fmt).date()
        except ValueError:
            continue
    return None


def compute_score(
    lower: str,
    tags: list[str],
    pain_points: list[str],
    method_signals: list[str],
    metric_signals: list[str],
    is_key_source: bool,
    is_recent: bool,
    candidate: Candidate,
) -> float:
    score = 0.0

    if {"广告出价", "ROAS预估"} & set(tags):
        score += 25
    else:
        score += min(15, len(tags) * 3)

    score += min(20, len(pain_points) * 4)

    landing_signals = ["实验", "ab", "离线", "上线", "收益", "架构", "指标", "复现", "小流量"]
    score += 15 if any(signal in lower for signal in landing_signals) else 6

    score += min(10, len(method_signals) * 2)
    score += min(10, len(metric_signals) * 2)
    score += 5 if is_key_source else 0
    score += 4 if is_recent else -8

    heat = candidate.metrics or {}
    reads = _safe_number(heat.get("reads") or heat.get("阅读"))
    likes = _safe_number(heat.get("likes") or heat.get("点赞"))
    if reads:
        score += min(2, reads / 50000)
    if likes:
        score += min(1, likes / 1000)

    if any(term in lower for term in ["纯科普", "趋势解读", "营销"]):
        score -= 5

    weak_relevance_signals = ["没有直接建模", "不直接改变 bidding", "不直接影响出价", "仅用于诊断"]
    if any(signal in lower for signal in weak_relevance_signals):
        score -= 12

    return max(0, min(100, score))


def _safe_number(value: Any) -> float:
    if value is None or value == "":
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def make_summary(content: str, max_len: int = 180) -> str:
    text = re.sub(r"\s+", " ", content).strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "..."


def make_core_method(tags: list[str], pain_points: list[str], methods: list[str]) -> str:
    if methods:
        return "识别到的方法信号：" + "、".join(methods[:6]) + "。"
    if "延迟回传" in pain_points:
        return "建议抽取短窗到长窗价值映射、延迟分布或生存分析建模思路。"
    if "校准偏差" in pain_points:
        return "建议重点关注分桶校准、行业/广告主校准和 ROI bucket calibration。"
    if "广告出价" in tags:
        return "建议关注出价系数、预算 pacing、ROI 约束和价值预估之间的联动。"
    return "需要进一步精读，确认是否包含可复现方法。"


def make_business_value(pain_points: list[str], metrics: list[str]) -> str:
    if pain_points:
        return "直接对应当前痛点：" + "、".join(pain_points) + "。"
    if metrics:
        return "涉及核心指标：" + "、".join(metrics) + "。"
    return "业务价值待精读确认。"


def make_offline_reproduction(pain_points: list[str], metrics: list[str]) -> str:
    metric_text = "、".join(metrics[:5]) if metrics else "ROAS MAE、ROI 分桶校准误差、排序相关性"
    if "延迟回传" in pain_points or "付费金额集中回传" in pain_points:
        return f"构造 6h/24h/72h/7d 多窗口 label，比较短窗模型、长窗映射模型和延迟校正模型，评估 {metric_text}。"
    if "校准偏差" in pain_points:
        return f"按广告主、行业、流量位、转化类型分桶，评估校准前后的 {metric_text}。"
    return f"用历史曝光、点击、转化和付费日志复现，离线评估 {metric_text}。"


def make_ab_test(pain_points: list[str], metrics: list[str]) -> str:
    targets = "、".join(metrics[:4]) if metrics else "GMV、ROI、消耗、预期花费"
    if "付费金额集中回传" in pain_points:
        return f"选择回传波动明显的广告主做小流量，对比出价稳定性、预算消耗节奏和 {targets}。"
    if "校准偏差" in pain_points:
        return f"按行业或广告主灰度校准版本，对比 ROI 达成率、消耗和 {targets}。"
    return f"选择预算稳定广告主做 5%-10% 流量灰度，对比 {targets}。"


def make_risks(pain_points: list[str]) -> str:
    risks = []
    if "延迟回传" in pain_points:
        risks.append("回传窗口选择会影响 label 可靠性")
    if "样本稀疏" in pain_points:
        risks.append("长尾广告主可能出现过拟合")
    if "校准偏差" in pain_points:
        risks.append("分桶过细会导致校准样本不足")
    return "；".join(risks) + "。" if risks else "需要确认数据口径、实验流量和业务约束。"


def make_example(pain_points: list[str], tags: list[str]) -> str:
    if "付费金额集中回传" in pain_points:
        return "例如某 IAP 广告前 6 小时付费很少，但第 24 小时集中回传。可用多窗口价值模型学习 6h 到 72h 的映射，避免早期出价过低。"
    if "延迟回传" in pain_points:
        return "例如用户点击后 10 分钟未付费，不应立即作为强负样本；延迟模型可降低其负样本权重，等待后续回传。"
    if "校准偏差" in pain_points:
        return "例如游戏广告主 pROAS 系统性高估 20%，分行业/广告主校准后，出价会更贴近真实 ROI。"
    if "广告出价" in tags:
        return "例如在 tROAS 出价中，用价值预估乘以预算 pacing 系数，动态控制 ROI 达成和消耗速度。"
    return "需要结合业务链路补充具体实验例子。"
