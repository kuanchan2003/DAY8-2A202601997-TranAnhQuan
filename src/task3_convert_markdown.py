"""
Task 3 — Convert toàn bộ file trong data/landing/ thành Markdown.

Sử dụng MarkItDown của Microsoft:
    https://github.com/microsoft/markitdown

Cài đặt:
    pip install "markitdown[pdf]"
    # Lưu ý: cần extra [pdf] để convert được file PDF. Chỉ "pip install markitdown"
    # (không có extra) sẽ báo MissingDependencyException khi convert PDF, dù JSON/DOCX
    # vẫn convert bình thường.

Hướng dẫn:
    1. Scan toàn bộ file trong data/landing/ (PDF, DOCX, JSON)
    2. Convert sang Markdown
    3. Lưu vào data/standardized/ giữ nguyên cấu trúc thư mục
"""

import json
from pathlib import Path

LANDING_DIR = Path(__file__).parent.parent / "data" / "landing"
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "standardized"


def convert_legal_docs():
    """Convert PDF/DOCX files trong data/landing/legal/ sang markdown."""
    legal_dir = LANDING_DIR / "legal"
    output_dir = OUTPUT_DIR / "legal"
    output_dir.mkdir(parents=True, exist_ok=True)

    if not legal_dir.exists():
        print("  ⚠ Thư mục legal/ chưa tồn tại. Bỏ qua.")
        return

    from markitdown import MarkItDown
    md = MarkItDown()

    converted = 0
    for filepath in legal_dir.iterdir():
        if filepath.suffix.lower() in (".pdf", ".docx", ".doc"):
            print(f"  Converting: {filepath.name}")
            try:
                result = md.convert(str(filepath))
                output_path = output_dir / f"{filepath.stem}.md"
                output_path.write_text(result.text_content, encoding="utf-8")
                print(f"    ✓ Saved: {output_path} ({len(result.text_content):,} chars)")
                converted += 1
            except Exception as e:
                print(f"    ✗ Error converting {filepath.name}: {e}")

    print(f"  ✓ Converted {converted} legal documents")


def convert_news_articles():
    """Convert JSON crawled articles trong data/landing/news/ sang markdown."""
    news_dir = LANDING_DIR / "news"
    output_dir = OUTPUT_DIR / "news"
    output_dir.mkdir(parents=True, exist_ok=True)

    if not news_dir.exists():
        print("  ⚠ Thư mục news/ chưa tồn tại. Bỏ qua.")
        return

    converted = 0
    for filepath in sorted(news_dir.iterdir()):
        if filepath.suffix.lower() == ".json":
            print(f"  Converting: {filepath.name}")
            try:
                data = json.loads(filepath.read_text(encoding="utf-8"))
                output_path = output_dir / f"{filepath.stem}.md"

                # Build markdown with metadata header
                title = data.get("title", "Unknown Title")
                url = data.get("url", "N/A")
                date_crawled = data.get("date_crawled", "N/A")
                content = data.get("content_markdown", "")

                header = f"# {title}\n\n"
                header += f"**Source:** {url}\n"
                header += f"**Crawled:** {date_crawled}\n\n---\n\n"

                full_content = header + content
                output_path.write_text(full_content, encoding="utf-8")
                print(f"    ✓ Saved: {output_path} ({len(full_content):,} chars)")
                converted += 1
            except Exception as e:
                print(f"    ✗ Error converting {filepath.name}: {e}")
        elif filepath.suffix.lower() in (".html", ".txt", ".md"):
            # Copy/rename non-JSON files directly
            print(f"  Copying: {filepath.name}")
            try:
                content = filepath.read_text(encoding="utf-8", errors="replace")
                output_path = output_dir / f"{filepath.stem}.md"
                output_path.write_text(content, encoding="utf-8")
                print(f"    ✓ Saved: {output_path}")
                converted += 1
            except Exception as e:
                print(f"    ✗ Error copying {filepath.name}: {e}")

    print(f"  ✓ Converted {converted} news articles")


def convert_all():
    """Convert toàn bộ files."""
    print("=" * 50)
    print("Task 3: Convert to Markdown (MarkItDown)")
    print("=" * 50)

    print("\n--- Legal Documents ---")
    convert_legal_docs()

    print("\n--- News Articles ---")
    convert_news_articles()

    # Count total output files
    total_md = list(OUTPUT_DIR.rglob("*.md"))
    print(f"\n✓ Done! {len(total_md)} markdown files created in: {OUTPUT_DIR}")


if __name__ == "__main__":
    convert_all()
