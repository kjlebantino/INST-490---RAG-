def chunk_pages(pages, size=450, overlap=75):
    """~600-token chunks (about 450 words) with overlap; keeps each chunk's starting page."""
    words = []
    for page, text in pages:
        words.extend((w, page) for w in text.replace("\x00", "").split())
    out, i = [], 0
    while i < len(words):
        window = words[i:i + size]
        out.append({"text": " ".join(w for w, _ in window), "page": window[0][1]})
        if i + size >= len(words):
            break
        i += size - overlap
    return out