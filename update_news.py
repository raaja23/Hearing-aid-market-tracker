"""Fetch hearing aid news from RSS feeds and keep the newest 50 in news.json."""
import json, re, sys, html, urllib.request, urllib.parse as up
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

LIMIT = 50
QUERIES = ["hearing aids", "Phonak OR Sonova", "Oticon OR ReSound OR Signia OR Starkey",
           "hearing aid India", "Auracast OR OTC hearing aid"]
FEEDS = ["https://hearingreview.com/feed"]
FEEDS += ["https://www.bing.com/news/search?format=rss&q=" + up.quote(q) for q in QUERIES]
FEEDS += ["https://news.google.com/rss/search?hl=en-IN&gl=IN&ceid=IN:en&q=" + up.quote(q) for q in QUERIES]
RELEVANT = re.compile(r"hearing|audiolog|phonak|sonova|oticon|demant|resound|signia|widex|starkey|auracast|cochlear", re.I)

def clean(text):
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return " ".join(text.split())

def shorten(text, n=500):
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"

def parse(xml, feed):
    for item in ET.fromstring(xml).iter("item"):
        f = {c.tag.split("}")[-1].lower(): (c.text or "") for c in item}
        title, link = clean(f.get("title")), f.get("link", "").strip()
        if "bing.com" in link:
            link = up.parse_qs(up.urlparse(link).query).get("url", [link])[0]
        summary = "" if "news.google" in feed else clean(f.get("description"))
        try:
            date = parsedate_to_datetime(f["pubdate"]).date().isoformat()
        except Exception:
            continue
        if not link.startswith("http") or not RELEVANT.search(title + " " + summary):
            continue
        yield {"date": date, "title": title, "link": link,
               "source": clean(f.get("source")) or up.urlparse(link).netloc.replace("www.", ""),
               "summary": shorten(summary) or "The feed gave no summary. Open the headline to read the full story."}

def key(n):
    return re.sub(r"\W+", "", n["title"].split(" - ")[0].lower())

def merge(old, new):
    seen, links, out = set(), set(), []
    for n in sorted(old + new, key=lambda n: n["date"], reverse=True):
        if key(n) not in seen and n["link"] not in links and n["date"] <= datetime.now(timezone.utc).date().isoformat():
            seen.add(key(n)); links.add(n["link"]); out.append(n)
    return out[:LIMIT]

def main():
    new = []
    for feed in FEEDS:
        try:
            req = urllib.request.Request(feed, headers={"User-Agent": "Mozilla/5.0 news-tracker"})
            with urllib.request.urlopen(req, timeout=30) as r:
                got = list(parse(r.read(), feed))
            print(len(got), feed); new += got
        except Exception as e:
            print("FAILED", feed, e)
    if not new:
        sys.exit("No feed returned news; news.json left unchanged.")
    with open("news.json", encoding="utf-8") as f:
        old = json.load(f)
    result = merge(old, new)
    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print("Saved", len(result))

if __name__ == "__main__":
    main()
