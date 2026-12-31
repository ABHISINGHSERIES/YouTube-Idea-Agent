#!/usr/bin/env python3
"""Daily public-source research, Hindi script generation and email reporting."""
from __future__ import annotations
import datetime as dt
import email.message
import html
import json
import os
import re
import smtplib
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs" / "data" / "latest.json"
CHANNEL = "ABHI SINGH SERIES"
YOUTUBE_STATUS = {"configured": False, "request_succeeded": False, "error": None}
GEMINI_STATUS = {"configured": False, "generation_succeeded": False, "error": None}
EMAIL_STATUS = {"configured": False, "sent": False, "error": None}
HEADERS = {"User-Agent": "YouTubeIdeaAgent/1.0 (+https://github.com/ABHISINGHSERIES/YouTube-Idea-Agent)"}

def get_json(url: str, headers: dict | None = None) -> dict:
    req = urllib.request.Request(url, headers={**HEADERS, **(headers or {})})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))

def google_news(query: str, limit: int = 8) -> list[dict]:
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({
        "q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"
    })
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            root = ET.fromstring(r.read())
        items = []
        for item in root.findall(".//item")[:limit]:
            title = item.findtext("title", "").strip()
            link = item.findtext("link", "").strip()
            pub = item.findtext("pubDate", "").strip()
            source = item.findtext("source", "").strip()
            if title and link:
                items.append({"title": title, "url": link, "published": pub, "source": source or "Google News"})
        return items
    except Exception as e:
        print("News RSS warning:", str(e))
        return []

def youtube_search(query: str, key: str, limit: int = 8) -> list[dict]:
    if not key:
        YOUTUBE_STATUS["configured"] = False
        return []
    YOUTUBE_STATUS["configured"] = True
    params = urllib.parse.urlencode({
        "part": "snippet", "type": "video", "q": query, "maxResults": limit,
        "order": "date", "publishedAfter": (dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=21)).isoformat().replace("+00:00","Z"),
        "key": key
    })
    try:
        data = get_json("https://www.googleapis.com/youtube/v3/search?" + params)
        YOUTUBE_STATUS["request_succeeded"] = True
        YOUTUBE_STATUS["error"] = None
        result = []
        for item in data.get("items", []):
            vid = item.get("id", {}).get("videoId")
            sn = item.get("snippet", {})
            if vid:
                result.append({
                    "title": sn.get("title", ""),
                    "url": "https://www.youtube.com/watch?v=" + vid,
                    "published": sn.get("publishedAt", ""),
                    "source": "YouTube search",
                    "channel": sn.get("channelTitle", "")
                })
        return result
    except Exception as e:
        YOUTUBE_STATUS["error"] = str(e)[:300]
        print("YouTube API warning:", str(e))
        return []

def collect_sources() -> list[dict]:
    queries = [
        "technology science discovery India world",
        "space astronomy NASA ISRO discovery",
        "nature wildlife environment research",
        "history geopolitics world explained",
        "artificial intelligence internet cybersecurity"
    ]
    all_items = []
    for q in queries:
        all_items.extend(google_news(q, 7))
    ykey = os.getenv("YOUTUBE_API_KEY", "")
    for q in ["science technology documentary Hindi", "world facts explained documentary", "space nature history documentary"]:
        all_items.extend(youtube_search(q, ykey, 6))
    unique = {}
    for item in all_items:
        key = re.sub(r"\W+", "", item.get("title", "").lower())
        if key and key not in unique:
            unique[key] = item
    return list(unique.values())

def fallback_ideas(sources: list[dict]) -> list[dict]:
    # Keep the dashboard useful even when public feeds are temporarily unavailable.
    if not sources:
        sources = [
            {"title":"How the internet really works: from a tap to a global network","url":"https://www.cloudflare.com/learning/network-layer/how-does-the-internet-work/","source":"Evergreen reference"},
            {"title":"How GPS satellites help your phone find its location","url":"https://www.gps.gov/systems/gps/","source":"Evergreen reference"},
            {"title":"How India's space programme grew and what comes next","url":"https://www.isro.gov.in/","source":"Evergreen reference"},
            {"title":"How artificial intelligence learns patterns from data","url":"https://www.ibm.com/think/topics/machine-learning","source":"Evergreen reference"},
            {"title":"Why Antarctica matters to the world's climate","url":"https://www.bas.ac.uk/about/antarctica/","source":"Evergreen reference"}
        ]
    selected = sources[:5]
    ideas = []
    for i, s in enumerate(selected, 1):
        title = re.sub(r"\s+-\s+[^-]+$", "", s["title"])
        ideas.append({
            "rank": i, "title": title, "hook": "एक ऐसी कहानी, जिसके पीछे की असली वजह शायद आपने कभी नहीं सुनी होगी।",
            "why_now": "यह विषय हाल की सार्वजनिक रिपोर्टिंग में सामने आया है।",
            "audience_angle": "सरल हिंदी में इसके पीछे का विज्ञान, इतिहास और भारत से जुड़ा पहलू समझाएँ।",
            "score": max(55, 78-i*3), "competition": "अभी सत्यापित नहीं",
            "script": "ओपनिंग: आज हम एक ऐसे विषय को समझेंगे जो दुनिया में चर्चा में है।\n\nमुख्य भाग: पहले इसकी पृष्ठभूमि समझते हैं। फिर देखते हैं कि यह क्यों महत्वपूर्ण है, इसके पीछे कौन-से तथ्य हैं और आम लोगों पर इसका क्या असर पड़ सकता है। हर दावे को भरोसेमंद स्रोत से जाँचें।\n\nनिष्कर्ष: इस कहानी से हमें क्या सीख मिलती है? अपनी राय कमेंट में बताइए।",
            "sources": [s]
        })
    return ideas

def generate_with_gemini(sources: list[dict]) -> list[dict]:
    key = os.getenv("GEMINI_API_KEY", "")
    if not key:
        GEMINI_STATUS["configured"] = False
        return fallback_ideas(sources)
    GEMINI_STATUS["configured"] = True
    compact = sources[:65]
    prompt = f"""
You are the research producer for {CHANNEL}, a Hindi documentary YouTube channel about technology, science, nature, history and world affairs. Use ONLY the supplied source items as factual leads; do not invent facts, numbers, quotes, dates or source URLs. Return valid JSON only, an array of exactly five objects with keys: title, hook, why_now, audience_angle, score (0-100), competition (qualitative estimate, clearly labelled estimate), script, sources (array of exact source objects copied from supplied items).
Choose five distinct, high-interest topics with a timely reason and strong explanatory potential for Indian Hindi-speaking viewers. Score is an editorial opportunity estimate, not a view prediction. Write each script in natural, simple spoken Hindi, documentary style, about 700-1000 Hindi words, with opening hook, context, 3-5 sections, transitions, balanced explanation, conclusion and CTA. Avoid sensationalism and unsupported claims. Cite source URLs in the sources array.
SOURCE ITEMS:
{json.dumps(compact, ensure_ascii=False)}
"""
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={urllib.parse.quote(key)}"
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.65, "responseMimeType": "application/json"}
    }).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type":"application/json", **HEADERS}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = json.loads(r.read().decode())
        raw = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw)
        if not isinstance(parsed, list) or len(parsed) < 5:
            raise ValueError("Gemini did not return five ideas")
        GEMINI_STATUS["generation_succeeded"] = True
        GEMINI_STATUS["error"] = None
        out = []
        for i, idea in enumerate(parsed[:5], 1):
            idea["rank"] = i
            idea["score"] = max(0, min(100, int(idea.get("score", 65))))
            idea["sources"] = idea.get("sources") or []
            out.append(idea)
        return out
    except Exception as e:
        GEMINI_STATUS["error"] = str(e)[:300]
        print("Gemini warning; using source-backed fallback:", str(e))
        return fallback_ideas(sources)

def build_report() -> dict:
    now = dt.datetime.now(dt.timezone.utc)
    sources = collect_sources()
    ideas = generate_with_gemini(sources)
    return {
        "generated_at": now.isoformat(),
        "timezone": "Asia/Kolkata",
        "channel": CHANNEL,
        "research_sources_count": len(sources),
        "youtube_api_enabled": YOUTUBE_STATUS["request_succeeded"],
        "youtube_api_configured": YOUTUBE_STATUS["configured"],
        "youtube_api_error": YOUTUBE_STATUS["error"],
        "ai_scripts_enabled": GEMINI_STATUS["generation_succeeded"],
        "gemini_api_configured": GEMINI_STATUS["configured"],
        "gemini_error": GEMINI_STATUS["error"],
        "email_configured": EMAIL_STATUS["configured"],
        "email_sent": EMAIL_STATUS["sent"],
        "email_error": EMAIL_STATUS["error"],
        "ideas": ideas,
        "methodology": "Public Google News RSS and optional YouTube Data API search. Opportunity scores are editorial estimates, not predictions. Verify facts independently before publishing."
    }

def email_report(report: dict) -> bool:
    user = os.getenv("SMTP_USER", "")
    password = os.getenv("SMTP_APP_PASSWORD", "")
    recipient = os.getenv("REPORT_TO", "")
    if not all([user, password, recipient]):
        EMAIL_STATUS["configured"] = False
        print("Email skipped: SMTP_USER, SMTP_APP_PASSWORD and REPORT_TO must be configured.")
        return False
    EMAIL_STATUS["configured"] = True
    date = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%d %b %Y")
    msg = email.message.EmailMessage()
    msg["Subject"] = f"Daily YouTube Ideas — {date}"
    msg["From"] = user
    msg["To"] = recipient
    lines = [f"{CHANNEL} — DAILY RESEARCH REPORT", f"Research items: {report['research_sources_count']}", ""]
    for idea in report["ideas"]:
        lines += [f"{idea['rank']}. {idea.get('title','Untitled')} (Opportunity score: {idea.get('score','N/A')}/100)",
                  f"Hook: {idea.get('hook','')}", f"Why now: {idea.get('why_now','')}", "",
                  "SCRIPT:", idea.get("script",""), "", "SOURCES:"]
        for src in idea.get("sources", []):
            lines.append(f"- {src.get('title','Source')}: {src.get('url','')}")
        lines.append("\n" + "="*65 + "\n")
    lines.append("Scores are editorial estimates, not guarantees. Verify all claims before publishing.")
    msg.set_content("\n".join(lines))
    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        EMAIL_STATUS["sent"] = True
        EMAIL_STATUS["error"] = None
        return True
    except Exception as e:
        EMAIL_STATUS["error"] = str(e)[:300]
        raise

def main():
    report = build_report()
    try:
        sent = email_report(report)
        print("Email sent." if sent else "Email not configured.")
    except Exception as e:
        print("Email delivery failed:", str(e))
        # Research output should still be published even if email is temporarily unavailable.
    report["email_configured"] = EMAIL_STATUS["configured"]
    report["email_sent"] = EMAIL_STATUS["sent"]
    report["email_error"] = EMAIL_STATUS["error"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(report['ideas'])} ideas from {report['research_sources_count']} public-source items.")
    if len(report["ideas"]) != 5:
        raise SystemExit("Expected exactly five ideas")

if __name__ == "__main__":
    main()
