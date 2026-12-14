"""Plain text from PDFs, HTML and text files, page by page."""
import pdfplumber
from bs4 import BeautifulSoup


def pages(path: str) -> list[tuple[int | None, str]]:
    if path.endswith(".pdf"):
        with pdfplumber.open(path) as pdf:
            return [(i + 1, p.extract_text() or "") for i, p in enumerate(pdf.pages)]
    raw = open(path, "rb").read().decode("utf-8", errors="replace")
    if path.endswith(".txt"):
        return [(None, raw)]
    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "form"]):
        tag.decompose()
    main = soup.find("main") or soup.body or soup
    return [(None, main.get_text("\n", strip=True))]


def title(path: str) -> str | None:
    if path.endswith(".pdf"):
        with pdfplumber.open(path) as pdf:
            return (pdf.metadata or {}).get("Title") or None
    if path.endswith(".txt"):
        return None
    soup = BeautifulSoup(open(path, "rb").read(), "html.parser")
    return soup.title.get_text(strip=True) if soup.title else None