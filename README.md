# Auto Research

推荐/信息流广告出价与 ROAS 预估情报系统 MVP。

它会读取候选公众号文章、论文、技术博客或报告，完成：

1. 正文读取或 URL 抓取。
2. 出价/ROAS/延迟回传/样本稀疏/校准偏差主题识别。
3. Top 50 候选排序。
4. 精读 10-20 篇摘要。
5. 可离线复现和小流量实验建议。
6. 生成 Markdown 周报。
7. 可选通过飞书机器人推送周报摘要。

完整需求见 [docs/ads_bid_intel_prd.md](docs/ads_bid_intel_prd.md)。

## 快速运行

直接分析一个或多个 URL：

```bash
cd /Users/jintumicang/Space/auto_research
python3 -m src.auto_research.cli run \
  --url "https://mp.weixin.qq.com/s/xxxx" \
  --url "https://example.com/article" \
  --output-dir reports
```

批量分析 URL 文件：

```bash
cd /Users/jintumicang/Space/auto_research
python3 -m src.auto_research.cli run \
  --urls-file data/urls.txt \
  --output-dir reports
```

`data/urls.txt` 一行放一个链接，支持 `#` 开头的注释行。

使用结构化样例输入：

```bash
cd /Users/jintumicang/Space/auto_research
python3 -m src.auto_research.cli run \
  --input data/sample_candidates.jsonl \
  --output-dir reports
```

生成文件示例：

```text
reports/ad_bid_research_weekly_YYYY-MM-DD.md
```

## 输入格式

推荐使用 `jsonl`，一行一个候选内容：

```json
{"title":"标题","source":"来源","author":"作者","published_at":"2026-05-20","type":"article","url":"https://example.com","content":"正文","metrics":{"reads":10000,"likes":120}}
```

字段说明：

1. `title`：必填。
2. `source`：公众号、论文会议、博客来源。
3. `published_at`：发布时间，推荐 `YYYY-MM-DD`。
4. `type`：`article`、`paper`、`blog`、`report`。
5. `url`：原文链接。
6. `content`：正文。MVP 阶段建议优先提供正文，避免公众号反爬影响。
7. `metrics`：阅读/点赞等，可选。

如果使用 `jsonl/csv`，但某些行只有 URL、没有正文，可以加 `--fetch-missing` 尝试抓取正文：

```bash
python3 -m src.auto_research.cli run \
  --input data/my_candidates.jsonl \
  --fetch-missing \
  --output-dir reports
```

## 飞书推送

先在飞书群创建自定义机器人，拿到 webhook，然后运行：

```bash
FEISHU_WEBHOOK_URL="https://open.feishu.cn/open-apis/bot/v2/hook/xxx" \
python3 -m src.auto_research.cli run \
  --input data/sample_candidates.jsonl \
  --output-dir reports
```

MVP 会把周报摘要推到飞书群，完整 Markdown 文件保存在本地。后续可升级为飞书文档 OpenAPI 自动创建文档。

## arXiv 论文深读

先设置 OpenAI Key，不要把真实 key 提交进仓库：

```bash
export OPENAI_API_KEY="你的 OpenAI API Key"
export OPENAI_MODEL="gpt-4.1"
```

分析单篇 arXiv 论文：

```bash
cd /Users/jintumicang/Space/auto_research
python3 -m src.auto_research.cli paper \
  --arxiv "https://arxiv.org/abs/2401.00001" \
  --output-dir paper_reports
```

批量分析：

```bash
python3 -m src.auto_research.cli paper \
  --arxiv-file data/arxiv_urls.txt \
  --output-dir paper_reports
```

每篇论文会生成一个独立目录：

```text
paper_reports/<arxiv_id>/
  metadata.json
  <arxiv_id>.pdf
  source/
  pages/page_001.png
  paper_deep_read.md
  paper_demo.md
```

如果只想下载 arXiv source、PDF 并渲染页面图片，不调用 LLM：

```bash
python3 -m src.auto_research.cli paper \
  --arxiv "https://arxiv.org/abs/2401.00001" \
  --skip-llm
```

## 项目结构

```text
config/research_config.json      主题、重点来源和指标配置
data/sample_candidates.jsonl     样例候选输入
docs/ads_bid_intel_prd.md        PRD 和技术方案
prompts/                         论文深读和 demo 生成 prompt
src/auto_research/               MVP 源码
reports/                         生成的周报
paper_reports/                   生成的论文报告
```
