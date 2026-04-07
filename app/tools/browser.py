import requests
import re
from html import unescape


def _html_to_text(html: str) -> str:
    # Remove script/style and tags for cleaner summarize input.
    cleaned = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.IGNORECASE)
    cleaned = re.sub(r"<style[\s\S]*?</style>", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = unescape(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned

def open_url(url: str):
    try:
        html = requests.get(url, timeout=10).text
        text = _html_to_text(html)
        return text[:6000]
    except:
        return "Cannot fetch URL"