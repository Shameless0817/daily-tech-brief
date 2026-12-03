"""Generate a local issue or deliver it through a signed-in Microsoft 365 mailbox."""
from __future__ import annotations

import argparse
import html
import json
import logging
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from editor import assess, contains, engineering_agent_topic, focuses_on_classic_rnn, summarize
from sources import AGENT_FEEDS, AUDIENCES, FEEDS, PERSPECTIVES, Item, community_scores, event_keys, fetch_feed, parse_feed, title_key

ROOT = Path(__file__).resolve().parent
DAY = 86400


def setup(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS entries(url TEXT PRIMARY KEY, source TEXT, title TEXT, ts INTEGER, description TEXT);
        CREATE INDEX IF NOT EXISTS entries_date ON entries(ts);
        CREATE TABLE IF NOT EXISTS sources(source TEXT PRIMARY KEY, last_ok INTEGER);
        CREATE TABLE IF NOT EXISTS issues(day TEXT PRIMARY KEY, content TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS selections(url TEXT PRIMARY KEY, title_key TEXT UNIQUE, day TEXT);
        CREATE TABLE IF NOT EXISTS translations(original TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS deliveries(day TEXT PRIMARY KEY, state TEXT NOT NULL);
    """)


def collect(last_ok, now, config):
    batches, notes = {}, []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {s: pool.submit(fetch_feed, s, last_ok.get(s), now) for s in FEEDS
                   if s not in AGENT_FEEDS or config.get("track_engineering_agents")}
        signal = pool.submit(community_scores, now - 7 * DAY) if config["community_signal"] else None
        for s, future in futures.items():
            try:
                batches[s], warning = future.result()
                if warning:
                    notes.append(warning)
            except Exception as ex:
                logging.warning("%s: %s", s, ex)
                notes.append(s + " 本次采集失败。")
        points, missing = signal.result() if signal else ({}, False)
        if missing:
            notes.append("部分社区热度暂不可用。")
    return batches, points, notes


def match_event(keys, groups):
    """Prefer a shared paper ID. Use titles or names only when an ID is missing."""
    fallback = None
    for known, record in groups:
        if keys.papers and known.papers:
            if keys.papers & known.papers:
                return known, record
        elif fallback is None and keys.labels & known.labels:
            fallback = known, record
    return fallback


@dataclass
class Candidate:
    score: float
    item: Item
    words: list[str]
    domains: list[str]
    topics: set[str]
    agent_topic: str
    related: list[Item] = field(default_factory=list)


def record_selection(db, item, day):
    key = "|".join([title_key(item.title), *sorted(event_keys(item.title, item.url).papers)])
    return db.execute("INSERT OR IGNORE INTO selections VALUES (?,?,?)", (item.url, key, day)).rowcount


def select_events(db, events, limit, today):
    domain_counts, topic_counts, source_counts = Counter(), Counter(), Counter()
    missing = {"学术", "企业"} & {PERSPECTIVES[e.item.source] for e in events}
    remaining = limit
    agent_topics_picked = set()
    while events and remaining:
        def priority(e):
            kind = PERSPECTIVES[e.item.source]
            reserve = limit >= 2 and remaining <= len(missing) and kind in missing
            return (reserve, -min(2, domain_counts[e.domains[0]]),
                    bool(e.agent_topic and e.agent_topic not in agent_topics_picked),
                    not any(topic_counts[t] >= 2 for t in e.topics),
                    -min(3, domain_counts[e.domains[0]]),
                    remaining < limit and kind in missing,
                    e.score + (1.5 if not source_counts[e.item.source] else 0))

        pos = max(range(len(events)), key=lambda i: priority(events[i]))
        event = events.pop(pos)
        if not record_selection(db, event.item, today):
            continue
        for related in event.related:
            record_selection(db, related, today)
        domain_counts[event.domains[0]] += 1
        topic_counts.update(event.topics)
        if event.agent_topic:
            agent_topics_picked.add(event.agent_topic)
        source_counts[event.item.source] += 1
        missing.discard(PERSPECTIVES[event.item.source])
        remaining -= 1
        yield event


def build(db, config, now, batches, points, notes, last_ok, *, offline=False):
    zone = timezone.utc if offline else None
    clock = datetime.fromtimestamp(now, zone)
    today = clock.date().isoformat()
    prior = db.execute("SELECT content FROM issues WHERE day=?", (today,)).fetchone()
    issue = json.loads(prior[0]) if prior else {"date": today, "items": [], "sources": []}
    # Keep the daily issue stable after mailing. Still save successful feeds for tomorrow.
    frozen = db.execute("SELECT 1 FROM deliveries WHERE day=? AND state IN ('sent','pending')", (today,)).fetchone()
    for s, items in batches.items():
        db.executemany("""INSERT INTO entries VALUES(?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET
            description=CASE WHEN length(excluded.description)>length(description) THEN excluded.description ELSE description END""",
                       [(it.url, it.source, it.title, it.timestamp, it.description) for it in items])
        if not any(note.startswith(s + " 历史回补未完成") for note in notes):
            db.execute("INSERT OR REPLACE INTO sources VALUES (?,?)", (s, now))
    if frozen:
        return issue
    previous = {s["url"]: s for s in issue["items"]}
    db.execute("DELETE FROM selections WHERE day=?", (today,))
    issue["items"] = []
    ranked = []
    for url, s, title, ts, desc in db.execute(
            "SELECT * FROM entries WHERE ts BETWEEN ? AND ? AND url NOT IN (SELECT url FROM selections)",
            (now - 7 * DAY, now)):
        cutoff = min(now - 36 * 3600, last_ok.get(s, now - 3 * DAY))
        if ts < cutoff and url not in previous:
            continue
        it = Item(s, title, url, ts, desc)
        if config.get("exclude_classic_rnns", False) and focuses_on_classic_rnn(it):
            continue
        agent_topic = engineering_agent_topic(it) if config.get("track_engineering_agents") else ""
        if s in AGENT_FEEDS and not agent_topic:
            continue
        score, words, domains = assess(it, now, config["interests"], points.get(url, 0), agent_topic)
        if score >= 0:
            ranked.append((score, it, words, domains, agent_topic))
    ranked.sort(key=lambda x: (-x[0], -x[1].timestamp, x[1].url))
    recently_picked = []
    since_day = datetime.fromtimestamp(now - 3 * DAY, zone).date().isoformat()
    for (content,) in db.execute("SELECT content FROM issues WHERE day>=? AND day<?", (since_day, today)):
        for former in json.loads(content)["items"]:
            known = event_keys(former["original"], former["url"])
            for link in former.get("related", []):
                known.include(event_keys(link["title"], link["url"]))
            recently_picked.append((known, former["published"]))
    groups = []
    for score, it, words, domains, agent_topic in ranked:
        keys = event_keys(it.title, it.url)
        recent = ((known, ts) for known, ts in recently_picked if abs(it.timestamp - ts) <= 3 * DAY)
        if match_event(keys, recent):
            continue
        match = match_event(keys, groups)
        if match is not None:
            known, event = match
            known.include(keys)
            event.related.append(it)
            if agent_topic and not event.agent_topic:
                event.agent_topic = agent_topic
                event.domains = list(dict.fromkeys([domains[0], *event.domains]))
            continue
        topics = {t for t in ("FPGA", "GPU", "RISC-V", "quantization", "KV cache", "Kubernetes") if contains(it.title, t)}
        groups.append((keys, Candidate(score, it, words, domains, topics, agent_topic)))
    events = [event for _, event in groups]
    for event in events:
        if PERSPECTIVES[event.item.source] == "企业" and any(
                PERSPECTIVES[r.source] == "企业" and r.source != event.item.source for r in event.related):
            event.score += 4
    for event in select_events(db, events, config["max_items"], today):
        it, words, domains = event.item, event.words, event.domains
        cached = previous.get(it.url)
        if cached and cached.get("summary_method") == config["summary"] and cached["mode"] in ("原文节选 · 机器翻译", "本地模型摘要", "原文摘录"):
            entry = dict(cached, points=points.get(it.url, 0), matches=words[:4], domains=domains,
                         audience="、".join(AUDIENCES[d] for d in domains))
        else:
            entry = summarize(it, domains, words, points.get(it.url, 0), config, db, offline=offline)
            entry["summary_method"] = config["summary"]
        issue["items"].append(entry)
        entry["perspective"] = PERSPECTIVES[it.source]
        entry["agent_topic"] = event.agent_topic
        entry["related"] = [{"source": r.source, "title": r.title, "url": r.url} for r in event.related]
    issue.update(sources=sorted(set(issue["sources"]) | set(batches)), notice=" ".join(notes),
                 updated=clock.strftime("%Y-%m-%d %H:%M"))
    db.execute("INSERT OR REPLACE INTO issues VALUES (?,?)", (today, json.dumps(issue, ensure_ascii=False)))
    return issue


def render(db, destination):
    records = [json.loads(row[0]) for row in db.execute("SELECT content FROM issues ORDER BY day DESC LIMIT 30")]
    data = json.dumps(records, ensure_ascii=False).replace("<", "\\u003c")
    markup = (ROOT / "reader.html").read_text(encoding="utf-8").replace("__ISSUES__", data)
    tmp = destination.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(markup, encoding="utf-8", newline="\n")
    os.replace(tmp, destination)


def email_content(issue):
    esc = html.escape
    pieces = [f'<h1 style="color:#17443b">技术早报</h1><p>{issue["date"]} · {len(issue["items"])} 条入选</p>']
    for s in issue["items"]:
        attribution = " · ".join(filter(None, [s.get("agent_topic"), s.get("perspective"), s["source"]]))
        pieces.extend([f'<p style="color:#32674e">{esc(" / ".join(s["domains"]))} · {esc(attribution)} · {datetime.fromtimestamp(s["published"]):%m-%d}</p>',
                       f'<h2><a href="{esc(s["url"])}">{esc(s["title"])}</a></h2>'])
        if s["note"]:
            pieces.append("<p>" + esc(s["note"]) + "</p>")
        for r in s.get("related", []):
            pieces.append(f'<p>同一事件 · <a href="{esc(r["url"])}">{esc(r["title"])}</a></p>')
        pieces.append(f'<p>适合关注的人　{esc(s["audience"])}</p><p style="color:#536467">{esc(s["mode"])} · {esc(s["original"])}</p><hr>')
    if not issue["items"]:
        pieces.append("<p>本期暂无符合条件的新动态。</p>")
    if issue["notice"]:
        pieces.append("<p>" + esc(issue["notice"]) + "</p>")
    lead = issue["items"][0]["title"][:55] if issue["items"] else "暂无入选动态"
    return {"subject": f'技术早报 {issue["date"]}｜{lead}', "html": "\n".join(pieces)}


def deliver(db, issue, pwsh):
    day = issue["date"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        state = db.execute("SELECT state FROM deliveries WHERE day=?", (day,)).fetchone()
        if state and state[0] == "sent":
            return "本期已提交发送"
        if state and state[0] == "pending":
            raise RuntimeError("上次发送结果未确认，请先在已发送邮件中核对。")
        db.execute("INSERT OR REPLACE INTO deliveries VALUES (?, 'pending')", (day,))
    cmd = [pwsh, "-NoProfile", "-NonInteractive", "-File", str(ROOT / "mail.ps1"), "-Mode", "send"]
    try:
        res = subprocess.run(cmd, input=json.dumps(email_content(issue), ensure_ascii=False).encode(),
                             capture_output=True, timeout=90, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        with db:
            db.execute("DELETE FROM deliveries WHERE day=?", (day,))
        raise
    with db:
        if res.returncode == 0:
            db.execute("UPDATE deliveries SET state='sent' WHERE day=?", (day,))
        elif res.returncode == 1:
            db.execute("DELETE FROM deliveries WHERE day=?", (day,))
    if res.returncode:
        raise RuntimeError(res.stderr.decode("utf-8", "replace").strip() or "邮件提交结果未确认。")
    return "Microsoft 365 已接受本期邮件"


def load_config():
    config = json.loads((ROOT / "settings.example.json").read_text(encoding="utf-8"))
    local = ROOT / "settings.json"
    if local.exists():
        config.update(json.loads(local.read_text(encoding="utf-8-sig")))
    if type(config["max_items"]) is not int or not 1 <= config["max_items"] <= 8:
        raise ValueError("max_items 应为 1 至 8")
    if not isinstance(config["interests"], list) or not all(isinstance(k, str) and k.strip() for k in config["interests"]):
        raise ValueError("interests 应为关键词字符串列表")
    if config["summary"] not in ("translate", "ollama", "original"):
        raise ValueError("summary 应为 translate、ollama 或 original")
    if type(config["exclude_classic_rnns"]) is not bool:
        raise ValueError("exclude_classic_rnns 应为 true 或 false")
    if type(config.get("track_engineering_agents", False)) is not bool:
        raise ValueError("track_engineering_agents 应为 true 或 false")
    return config


def demo(config, directory):
    fixtures = ROOT / "examples" / "feeds"
    files = {"arXiv cs.AR": "arxiv.xml", "Hugging Face": "huggingface.xml", "vLLM": "vllm.json"}
    batches = {s: parse_feed(s, (fixtures / name).read_bytes()) for s, name in files.items()}
    now = int(datetime(2026, 1, 15, 12, tzinfo=timezone.utc).timestamp())
    points = {"https://example.org/atlas-note": 16} if config["community_signal"] else {}
    directory.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(":memory:")
    try:
        setup(db)
        issue = build(db, dict(config, summary="original"), now, batches, points,
                      ["离线演示 · 使用合成样例和固定时间。"], {}, offline=True)
        destination = directory / "演示早报.html"
        render(db, destination)
        print(f'{issue["date"]}，{len(issue["items"])} 条样例 → {destination}')
    finally:
        db.close()


def run(args):
    config = load_config()
    if args.demo:
        demo(config, args.directory)
        return
    state_dir = args.directory / "data"
    state_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=state_dir / "运行.log", level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(message)s")
    db = sqlite3.connect(state_dir / "digest.sqlite3", timeout=180)
    try:
        setup(db)
        now = int(time.time())
        last_ok = dict(db.execute("SELECT * FROM sources"))
        batches, points, notes = collect(last_ok, now, config)
        if not batches:
            raise RuntimeError("全部来源暂时不可用，保留上一份早报并等待重试。")
        with db:
            db.execute("BEGIN IMMEDIATE")
            issue = build(db, config, now, batches, points, notes, last_ok)
        with db:
            db.execute("BEGIN IMMEDIATE")
            render(db, args.directory / "早报.html")
        report = f'{issue["date"]}，{len(issue["items"])} 条动态'
        if args.deliver:
            if not args.pwsh:
                raise RuntimeError("未找到 PowerShell 7")
            report += "，" + deliver(db, issue, args.pwsh)
        logging.info(report)
        if sys.stdout:
            print(report)
    finally:
        db.close()


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if stream is not None:
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--deliver", action="store_true", help="通过已授权的邮箱投递本期早报")
    modes.add_argument("--demo", action="store_true", help="使用固定样例离线生成演示早报")
    p.add_argument("--directory", type=Path, default=ROOT / "out", help="早报和数据的保存目录")
    p.add_argument("--pwsh", default=shutil.which("pwsh"), help="PowerShell 7 路径")
    try:
        run(p.parse_args())
    except Exception as ex:
        logging.exception("运行失败")
        if sys.stderr:
            print(ex, file=sys.stderr)
        sys.exit(1)
