"""Public feeds, article metadata and community activity for the daily brief."""
from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

SOURCE_INFO = {
    # URL, usual subject, editorial perspective. A corporate research paper
    # posted on arXiv is still covered as research.
    "arXiv cs.AR": ("https://rss.arxiv.org/rss/cs.AR", "硬件", "学术"),
    "Hugging Face": ("https://huggingface.co/blog/feed.xml", "LLM", "社区"),
    "vLLM": ("https://api.github.com/repos/vllm-project/vllm/releases?per_page=20", "Infra", "社区"),
    "arXiv cs.CL": ("https://rss.arxiv.org/rss/cs.CL", "LLM", "学术"),
    "arXiv cs.DC": ("https://rss.arxiv.org/rss/cs.DC", "Infra", "学术"),
    "Kubernetes": ("https://kubernetes.io/feed.xml", "Infra", "社区"),
    "NVIDIA Newsroom": ("https://nvidianews.nvidia.com/rss.xml", "硬件", "企业"),
    "Cerebras": ("https://www.cerebras.ai/company/press-release", "硬件", "企业"),
    "AWS News": ("https://aws.amazon.com/blogs/aws/feed/", "Infra", "企业"),
    "OpenAI News": ("https://openai.com/news/rss.xml", "LLM", "企业"),
    "Cadence AI": ("https://community.cadence.com/cadence_blogs_8/b/artificial-intelligence/rss", "硬件", "企业"),
    "AWS Cloud Operations": ("https://aws.amazon.com/blogs/mt/feed/", "Infra", "企业"),
    "arXiv cs.SE": ("https://rss.arxiv.org/rss/cs.SE", "Infra", "学术"),
}
AGENT_FEEDS = {"Cadence AI", "AWS Cloud Operations", "arXiv cs.SE"}
FEEDS = {name: info[0] for name, info in SOURCE_INFO.items()}
DOMAINS = {name: info[1] for name, info in SOURCE_INFO.items()}
PERSPECTIVES = {name: info[2] for name, info in SOURCE_INFO.items()}
AUDIENCES = {
    "硬件": "芯片架构与性能研究者",
    "LLM": "模型开发者与评测人员",
    "Infra": "训练与推理平台工程师",
}


def request(url, *, payload=None, timeout=14, limit=6_000_000):
    headers = {"User-Agent": "PersonalTechBrief/1.0 (personal daily digest)"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = Request(url, headers=headers, data=None if payload is None else json.dumps(payload).encode())
    with urlopen(req, timeout=timeout) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("响应过大")
    return data


def normalize_url(value):
    try:
        u = urlsplit(value.strip())
        if u.scheme.lower() not in ("http", "https") or not u.hostname or u.username:
            return ""
        host, path = u.hostname.lower(), u.path.rstrip("/")
        if host in ("arxiv.org", "www.arxiv.org", "export.arxiv.org"):
            host = "arxiv.org"
            path = re.sub(r"^/(?:pdf|html)/", "/abs/", path)
            path = re.sub(r"(?:v\d+)?(?:\.pdf)?$", "", path)
        return urlunsplit(("https", host, path, "", ""))
    except ValueError:
        return ""


def compact(s):
    return " ".join(html.unescape(s).split())


def stamp(s):
    try:
        dt = parsedate_to_datetime(s)
    except (ValueError, TypeError):
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return int(dt.astimezone(timezone.utc).timestamp())


def title_key(title):
    return " ".join(re.findall(r"\w+", title.casefold()))


@dataclass
class EventKeys:
    papers: set[str]
    labels: set[str]

    def include(self, other):
        self.papers.update(other.papers)
        self.labels.update(other.labels)


ARXIV_ID = r"(?:\d{4}\.\d{4,5}|[a-z][a-z.-]*/\d{7})"
GENERIC_PREFIXES = {
    "analysis", "announcing", "benchmark", "dram", "fpga", "hardware", "inference",
    "introducing", "overview", "performance", "release", "review", "risc-v",
    "software", "training", "transformers", "tutorial", "update",
}


def event_keys(title, url):
    """An arXiv URL identifies its own paper even when the title cites another."""
    link = urlsplit(normalize_url(url))
    paper = re.fullmatch(r"/abs/(" + ARXIV_ID + ")", link.path, re.I) if link.hostname == "arxiv.org" else None
    if paper:
        papers = {paper[1].lower()}
    else:
        refs = re.findall(r"\barxiv(?:\.org/(?:abs|pdf|html)/|:\s*)(" + ARXIV_ID + r")(?:v\d+)?\b", title, re.I)
        papers = {ref.lower() for ref in refs}
        if len(papers) > 1:
            papers.clear()  # A comparison article does not identify one paper.
    labels = {"title:" + title_key(title)}
    lead = re.match(r"(?:(?:introducing|announcing|releasing)\s+)?([A-Za-z][\w.-]{3,}(?:\s+v?\d+(?:\.\d+){1,3})?)\s*[:：]", title, re.I)
    if lead:
        name = lead[1].casefold()
        if name not in GENERIC_PREFIXES:
            labels.add("named:" + name)
    return EventKeys(papers, labels)


@dataclass
class Item:
    source: str
    title: str
    url: str
    timestamp: int
    description: str


class CerebrasReleases(HTMLParser):
    """Read dated release cards, ignoring undated navigation and hero links."""
    def __init__(self):
        super().__init__()
        self.url = ""
        self.parts = []
        self.items = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            path = dict(attrs).get("href") or ""
            self.url = "https://www.cerebras.ai" + path if path.startswith("/press-release/") else ""
            self.parts = []

    def handle_data(self, data):
        if self.url and data.strip():
            self.parts.append(compact(data))

    def handle_endtag(self, tag):
        if tag != "a" or not self.url:
            return
        for i, part in enumerate(self.parts):
            if i and re.fullmatch(r"[A-Z][a-z]+ \d{1,2}, \d{4}", part):
                # The index provides a civil date, not an instant. Anchor it to
                # the reader's local day so that the UI shows the publisher's date.
                published = parsedate_to_datetime(part + " 00:00:00")
                self.items.append(Item("Cerebras", " ".join(self.parts[:i]), self.url, int(published.timestamp()), ""))
                break
        self.url = ""


def parse_feed(source, data):
    items = []
    if source == "Cerebras":
        parser = CerebrasReleases()
        parser.feed(data.decode("utf-8"))
        if not parser.items:
            raise ValueError("Cerebras 新闻列表没有可识别的日期和标题")
        items = parser.items
    elif source == "vLLM":
        for release in json.loads(data):
            tag = release["tag_name"]
            if release["draft"] or release["prerelease"] or re.search(r"(?:rc|alpha|beta|dev)\d*", tag, re.I):
                continue
            notes = (release.get("body") or "").replace("\r", "")
            overview = re.split(r"^##\s+(?:TL;DR|Highlights|Release Highlights)\s*$", notes, maxsplit=1, flags=re.M | re.I)[-1]
            bullets = [line.strip(" -*") for line in overview.splitlines() if line.startswith(("- ", "* "))]
            description = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", " ".join(bullets[:4])).replace("**", "")
            items.append(Item(source, "vLLM " + tag, normalize_url(release["html_url"]),
                              stamp(release["published_at"]), compact(description)[:2200]))
    else:
        root = ET.fromstring(data)
        channel = root.find("channel")
        if channel is None:
            raise ValueError("订阅格式异常")
        for node in channel.findall("item"):
            title = compact(node.findtext("title") or "")
            url = normalize_url(node.findtext("link") or "")
            date = node.findtext("pubDate") or channel.findtext("pubDate")
            if not (title and url and date):
                continue
            if node.findtext("{http://arxiv.org/schemas/atom}announce_type") in ("replace", "replace-cross"):
                continue
            desc = node.findtext("description") or ""
            if source.startswith("arXiv "):
                desc = desc.partition("Abstract:")[2] or desc
            items.append(Item(source, title, url, stamp(date), compact(re.sub(r"<[^>]+>", " ", desc))[:4500]))
    return [it for it in items if it.url]


def fetch_feed(source, since, now):
    items = parse_feed(source, request(FEEDS[source]))
    notice = ""
    # arXiv's feed is a single announcement batch. Recover older papers after missed runs.
    if source.startswith("arXiv ") and since and now - since > 38 * 3600:
        start = datetime.fromtimestamp(max(since - 86400, now - 7 * 86400), timezone.utc)
        end = datetime.fromtimestamp(now, timezone.utc)
        query = "cat:%s AND submittedDate:[%s TO %s]" % (source.split()[1], start.strftime("%Y%m%d%H%M"), end.strftime("%Y%m%d%H%M"))
        params = urlencode({"search_query": query, "sortBy": "submittedDate", "sortOrder": "descending", "max_results": 100})
        try:
            root = ET.fromstring(request("https://export.arxiv.org/api/query?" + params))
            ns = {"a": "http://www.w3.org/2005/Atom"}
            for entry in root.findall("a:entry", ns):
                url = normalize_url(entry.findtext("a:id", "", ns))
                if not url.startswith("https://arxiv.org/abs/"):
                    continue
                items.append(Item(source, compact(entry.findtext("a:title", "", ns)), url,
                                  stamp(entry.findtext("a:published", "", ns)), compact(entry.findtext("a:summary", "", ns))))
        except Exception:
            notice = source + " 历史回补未完成，已保留当前订阅。"
    return items, notice


class MetaDescription(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = {}
        self.in_main = False
        self.parts = None
        self.paragraphs = []

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.in_main = True
        if tag == "p" and self.in_main:
            self.parts = []
        if tag == "meta":
            attrs = dict(attrs)
            key = attrs.get("property") or attrs.get("name")
            if key in ("og:description", "description"):
                self.values[key] = compact(attrs.get("content") or "")

    def handle_data(self, data):
        if self.parts is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "p" and self.parts is not None:
            value = compact("".join(self.parts))
            if len(value) >= 65 and value.count("|") < 2:
                self.paragraphs.append(value)
            self.parts = None
        if tag == "main":
            self.in_main = False


def article_description(item):
    if item.description or not item.url.startswith("https://huggingface.co/blog/"):
        return item.description
    try:
        parser = MetaDescription()
        parser.feed(request(item.url, limit=4_000_000).decode("utf-8", "replace"))
        if parser.paragraphs:
            return " ".join(parser.paragraphs[:6])[:4500]
        for value in parser.values.values():
            if len(value) > 40 and not value.startswith("We’re on a journey"):
                return value[:1800]
    except Exception:
        pass
    return ""


def community_scores(since):
    # The three searches match public source URLs. Missing matches carry no penalty.
    result, failed = {}, False
    for host in ("arxiv.org", "huggingface.co", "github.com/vllm-project/vllm"):
        params = urlencode({"query": host, "restrictSearchableAttributes": "url", "tags": "story",
                            "numericFilters": f"created_at_i>{since}", "hitsPerPage": 100})
        try:
            hits = json.loads(request("https://hn.algolia.com/api/v1/search?" + params, timeout=5))["hits"]
            for hit in hits:
                url = normalize_url(hit.get("url") or "")
                if url:
                    result[url] = max(result.get(url, 0), hit.get("points") or 0)
        except Exception:
            failed = True
    return result, failed
