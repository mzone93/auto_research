from __future__ import annotations

import gzip
import json
import re
import shutil
import tarfile
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class ArxivPaperBundle:
    arxiv_id: str
    work_dir: Path
    source_archive: Path
    source_dir: Path
    pdf_path: Path
    tex_text: str
    tex_files: list[Path]
    page_images: list[Path]


def prepare_arxiv_paper(
    arxiv_url_or_id: str,
    output_dir: str | Path,
    max_tex_chars: int = 180_000,
    max_pages: int = 8,
) -> ArxivPaperBundle:
    arxiv_id = parse_arxiv_id(arxiv_url_or_id)
    safe_id = arxiv_id.replace("/", "_")
    work_dir = Path(output_dir) / safe_id
    source_dir = work_dir / "source"
    pages_dir = work_dir / "pages"
    work_dir.mkdir(parents=True, exist_ok=True)
    source_dir.mkdir(parents=True, exist_ok=True)
    pages_dir.mkdir(parents=True, exist_ok=True)

    source_archive = work_dir / f"{safe_id}_source"
    pdf_path = work_dir / f"{safe_id}.pdf"
    download_file(arxiv_source_url(arxiv_id), source_archive)
    download_file(arxiv_pdf_url(arxiv_id), pdf_path)

    extract_arxiv_source(source_archive, source_dir)
    tex_files = collect_tex_files(source_dir)
    tex_text = read_tex_files(tex_files, max_chars=max_tex_chars)
    page_images = render_pdf_pages(pdf_path, pages_dir, max_pages=max_pages)

    bundle = ArxivPaperBundle(
        arxiv_id=arxiv_id,
        work_dir=work_dir,
        source_archive=source_archive,
        source_dir=source_dir,
        pdf_path=pdf_path,
        tex_text=tex_text,
        tex_files=tex_files,
        page_images=page_images,
    )
    write_metadata(bundle)
    return bundle


def parse_arxiv_id(value: str) -> str:
    value = value.strip()
    patterns = [
        r"arxiv\.org/(?:abs|pdf|e-print)/([^?#]+)",
        r"^([0-9]{4}\.[0-9]{4,5}(?:v[0-9]+)?)$",
        r"^([a-z-]+(?:\.[A-Z]{2})?/[0-9]{7}(?:v[0-9]+)?)$",
    ]
    for pattern in patterns:
        match = re.search(pattern, value, flags=re.IGNORECASE)
        if match:
            arxiv_id = match.group(1)
            return arxiv_id.removesuffix(".pdf")
    raise ValueError(f"Cannot parse arXiv id from: {value}")


def arxiv_source_url(arxiv_id: str) -> str:
    return f"https://arxiv.org/e-print/{arxiv_id}"


def arxiv_pdf_url(arxiv_id: str) -> str:
    return f"https://arxiv.org/pdf/{arxiv_id}"


def download_file(url: str, output_path: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "auto-research/0.1"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        with output_path.open("wb") as fh:
            shutil.copyfileobj(resp, fh)


def extract_arxiv_source(source_archive: Path, source_dir: Path) -> None:
    for child in source_dir.iterdir():
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()

    if tarfile.is_tarfile(source_archive):
        with tarfile.open(source_archive, "r:*") as tar:
            safe_extract_tar(tar, source_dir)
        return

    raw = source_archive.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        tex_path = source_dir / "main.tex"
        tex_path.write_bytes(gzip.decompress(raw))
        return

    (source_dir / "source.bin").write_bytes(raw)


def safe_extract_tar(tar: tarfile.TarFile, path: Path) -> None:
    root = path.resolve()
    for member in tar.getmembers():
        target = (path / member.name).resolve()
        if root not in target.parents and target != root:
            raise RuntimeError(f"Unsafe tar path: {member.name}")
    tar.extractall(path)


def collect_tex_files(source_dir: Path) -> list[Path]:
    tex_files = sorted(source_dir.rglob("*.tex"))
    bbl_files = sorted(source_dir.rglob("*.bbl"))
    tex_files = sorted(tex_files, key=lambda path: (0 if looks_like_main_tex(path) else 1, str(path)))
    return tex_files + bbl_files


def looks_like_main_tex(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    return "\\documentclass" in text or "\\begin{document}" in text


def read_tex_files(tex_files: list[Path], max_chars: int) -> str:
    parts: list[str] = []
    remaining = max_chars
    for path in tex_files:
        if remaining <= 0:
            break
        text = path.read_text(encoding="utf-8", errors="ignore")
        header = f"\n\n===== FILE: {path.name} =====\n\n"
        chunk = (header + text)[:remaining]
        parts.append(chunk)
        remaining -= len(chunk)
    return "".join(parts)


def render_pdf_pages(pdf_path: Path, pages_dir: Path, max_pages: int) -> list[Path]:
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError("PyMuPDF is required to render PDF pages. Run: pip install -e .") from exc

    images: list[Path] = []
    doc = fitz.open(pdf_path)
    page_count = min(len(doc), max_pages)
    for index in range(page_count):
        page = doc[index]
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        image_path = pages_dir / f"page_{index + 1:03d}.png"
        pix.save(image_path)
        images.append(image_path)
    doc.close()
    return images


def write_metadata(bundle: ArxivPaperBundle) -> None:
    payload = asdict(bundle)
    for key in ["work_dir", "source_archive", "source_dir", "pdf_path"]:
        payload[key] = str(payload[key])
    payload["tex_files"] = [str(path) for path in bundle.tex_files]
    payload["page_images"] = [str(path) for path in bundle.page_images]
    payload["tex_text"] = f"{len(bundle.tex_text)} chars"
    (bundle.work_dir / "metadata.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
