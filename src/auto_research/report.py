from __future__ import annotations

from datetime import date
from pathlib import Path

from .models import Analysis


def write_weekly_report(
    analyses: list[Analysis],
    output_dir: str | Path,
    report_date: date | None = None,
    top_n: int = 50,
    focus_n: int = 20,
) -> Path:
    report_date = report_date or date.today()
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    path = output / f"ad_bid_research_weekly_{report_date.isoformat()}.md"
    content = render_weekly_report(analyses, report_date, top_n, focus_n)
    path.write_text(content, encoding="utf-8")
    return path


def render_weekly_report(
    analyses: list[Analysis],
    report_date: date,
    top_n: int = 50,
    focus_n: int = 20,
) -> str:
    top = analyses[:top_n]
    focus = analyses[:focus_n]
    lines: list[str] = []
    lines.append(f"# 广告出价与 ROAS 预估情报周报 - {report_date.isoformat()}")
    lines.append("")
    lines.append("## 本周结论")
    lines.extend(render_conclusions(top))
    lines.append("")
    lines.append("## Top 50 候选")
    lines.append("")
    lines.append("| 排名 | 分数 | 标题 | 来源 | 日期 | 主题 | 痛点 | 链接 |")
    lines.append("|---:|---:|---|---|---|---|---|---|")
    for idx, item in enumerate(top, 1):
        c = item.candidate
        lines.append(
            "| {idx} | {score:.2f} | {title} | {source} | {date} | {tags} | {pains} | {url} |".format(
                idx=idx,
                score=item.score,
                title=escape_md(c.title),
                source=escape_md(c.source),
                date=escape_md(c.published_at),
                tags=escape_md("、".join(item.tags)),
                pains=escape_md("、".join(item.pain_points)),
                url=f"[原文]({c.url})" if c.url else "",
            )
        )

    lines.append("")
    lines.append("## 精读候选")
    for idx, item in enumerate(focus, 1):
        c = item.candidate
        lines.append("")
        lines.append(f"### {idx}. {c.title}")
        lines.append("")
        lines.append(f"- 来源：{c.source or '未知'}")
        lines.append(f"- 发布时间：{c.published_at or '未知'}")
        lines.append(f"- 类型：{c.type}")
        lines.append(f"- 推荐指数：{item.score:.2f}")
        lines.append(f"- 主题标签：{'、'.join(item.tags) or '待确认'}")
        lines.append(f"- 对应痛点：{'、'.join(item.pain_points) or '待确认'}")
        lines.append(f"- 是否重点来源：{'是' if item.is_key_source else '否'}")
        if c.url:
            lines.append(f"- 原文链接：{c.url}")
        lines.append("")
        lines.append(f"摘要：{item.summary}")
        lines.append("")
        lines.append(f"核心方法：{item.core_method}")
        lines.append("")
        lines.append(f"为什么有价值：{item.business_value}")
        lines.append("")
        lines.append(f"可离线复现方式：{item.offline_reproduction}")
        lines.append("")
        lines.append(f"小流量实验设计：{item.ab_test}")
        lines.append("")
        lines.append(f"风险与限制：{item.risks}")
        lines.append("")
        lines.append(f"简单例子：{item.example}")

    lines.append("")
    lines.append("## 可实验清单")
    lines.extend(render_experiment_list(focus[:10]))
    return "\n".join(lines) + "\n"


def render_conclusions(top: list[Analysis]) -> list[str]:
    if not top:
        return ["本周没有候选内容。"]

    pain_counts: dict[str, int] = {}
    tag_counts: dict[str, int] = {}
    for item in top:
        for pain in item.pain_points:
            pain_counts[pain] = pain_counts.get(pain, 0) + 1
        for tag in item.tags:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1

    top_pains = sorted(pain_counts.items(), key=lambda kv: kv[1], reverse=True)[:3]
    top_tags = sorted(tag_counts.items(), key=lambda kv: kv[1], reverse=True)[:3]

    lines = [
        f"1. 本周最高分内容是《{top[0].candidate.title}》，推荐指数 {top[0].score:.2f}。",
        "2. 高频主题：" + ("、".join(name for name, _ in top_tags) if top_tags else "待确认") + "。",
        "3. 高频痛点：" + ("、".join(name for name, _ in top_pains) if top_pains else "待确认") + "。",
        "4. 建议优先精读 Top 10，并从其中挑选 1-2 个延迟回传/校准相关方案做离线复现。",
    ]
    return lines


def render_experiment_list(items: list[Analysis]) -> list[str]:
    lines: list[str] = []
    if not items:
        return ["暂无可实验候选。"]
    for idx, item in enumerate(items, 1):
        lines.append("")
        lines.append(f"### 实验 {idx}：{item.candidate.title}")
        lines.append("")
        lines.append(f"- 对应痛点：{'、'.join(item.pain_points) or '待确认'}")
        lines.append(f"- 实验假设：该方法可以改善 {', '.join(item.metrics[:4]) or 'ROAS/ROI/GMV/消耗'}。")
        lines.append(f"- 离线复现：{item.offline_reproduction}")
        lines.append(f"- 小流量实验：{item.ab_test}")
        lines.append("- 工程复杂度：待评估")
        lines.append("- 优先级：P1" if item.score >= 60 else "- 优先级：P2")
    return lines


def escape_md(value: str) -> str:
    return (value or "").replace("|", "\\|").replace("\n", " ")
