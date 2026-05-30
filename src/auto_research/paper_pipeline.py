from __future__ import annotations

from pathlib import Path

from .arxiv_client import ArxivPaperBundle, prepare_arxiv_paper
from .llm import call_openai_markdown


PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"


def analyze_arxiv_paper(
    arxiv_url_or_id: str,
    output_dir: str | Path = "paper_reports",
    model: str | None = None,
    max_tex_chars: int = 180_000,
    max_pages: int = 8,
    skip_llm: bool = False,
) -> tuple[ArxivPaperBundle, Path | None, Path | None]:
    bundle = prepare_arxiv_paper(
        arxiv_url_or_id,
        output_dir=output_dir,
        max_tex_chars=max_tex_chars,
        max_pages=max_pages,
    )
    if skip_llm:
        return bundle, None, None

    deep_report_path = bundle.work_dir / "paper_deep_read.md"
    demo_path = bundle.work_dir / "paper_demo.md"

    deep_prompt = load_prompt("paper_deep_read.md")
    paper_input = render_paper_input(bundle)
    deep_report = call_openai_markdown(
        prompt=deep_prompt,
        text=paper_input,
        image_paths=bundle.page_images,
        model=model,
    )
    deep_report_path.write_text(deep_report, encoding="utf-8")

    demo_prompt = load_prompt("paper_demo.md")
    demo_report = call_openai_markdown(
        prompt=demo_prompt,
        text=deep_report,
        image_paths=[],
        model=model,
        max_output_tokens=8000,
    )
    demo_path.write_text(demo_report, encoding="utf-8")
    return bundle, deep_report_path, demo_path


def load_prompt(name: str) -> str:
    path = PROMPTS_DIR / name
    return path.read_text(encoding="utf-8")


def render_paper_input(bundle: ArxivPaperBundle) -> str:
    image_list = "\n".join(f"- {path}" for path in bundle.page_images)
    tex_list = "\n".join(f"- {path}" for path in bundle.tex_files)
    return f"""# Paper Input

arXiv ID: {bundle.arxiv_id}
PDF path: {bundle.pdf_path}

## TeX source files

{tex_list or "No TeX files found."}

## Page image resources

{image_list or "No page images rendered."}

## Full TeX text

```tex
{bundle.tex_text}
```
"""
