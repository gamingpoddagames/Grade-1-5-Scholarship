#!/usr/bin/env python3
"""Deterministic school-content publisher. No AI and no third-party Python packages."""
import argparse
from blogger_link_safety import FACEBOOK_LANDING_URL, validate_blogger_links
import datetime as dt
import html
import json
import os
import pathlib
import urllib.error
import urllib.parse
import urllib.request
import unicodedata
from build_resources import all_questions
from visual_quiz import select, image_credit
from font_safety import check_caption
from social_text import clean_caption, clean_quiz_lines

BASE = pathlib.Path(__file__).resolve().parent
BANK = BASE / "questions.json"
BLOG = FACEBOOK_LANDING_URL

def make_content(day, output_dir):
    # Use exactly the same curated photo-question as the Reel renderer.
    item = select(day)
    # Keep Sinhala text in standard Unicode NFC form.
    item = {key: (unicodedata.normalize("NFC", value) if isinstance(value, str) else [unicodedata.normalize("NFC", v) for v in value] if isinstance(value, list) else value) for key, value in item.items()}
    item["content_date"] = day.isoformat()
    correct = item["choices"][item["answer"]]
    # Plain Sinhala Facebook copy: avoid emoji/font fallback at the start of a line.
    title = f"පුංචි නැණ මඟ - {item['grade']} ශ්‍රේණිය - {item['topic']}"
    facebook_title = clean_quiz_lines(item["grade"], item["topic"])
    message = "\n".join([
        facebook_title,
        "",
        "අද පුහුණු ප්‍රශ්නය",
        item["q"],
        "",
        *[f"{chr(65 + i)}) {choice}" for i, choice in enumerate(item["choices"])],
        "",
        "දරුවාට මුලින් පිළිතුර තෝරාගැනීමට අවස්ථාව දෙන්න.",
        "",
        "ඔබේ පිළිතුර A, B, C හෝ D ලෙස අදහස් දක්වන්න.",
        "",
        "ඡායාරූපය: " + image_credit(item),
        "",
        f"නොමිලේ සිංහල පාඩම් සහ අලුත් ලිපි: {BLOG}",
        "",
        "#Grade5Scholarship #SinhalaPictureQuiz"
    ])
    message = clean_caption(message)
    check_caption(message)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "facebook_post.txt").write_text(message, encoding="utf-8")
    (output_dir / "question.json").write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding="utf-8")
    paper = (f"<!doctype html><html lang='si'><meta charset='utf-8'>"
             f"<title>{html.escape(title)}</title>"
             "<link rel='stylesheet' href='https://fonts.googleapis.com/css2?family=Noto+Sans+Sinhala:wght@400;700&display=swap'>"
             "<style>body{font-family:'Noto Sans Sinhala','Iskoola Pota','Nirmala UI',sans-serif;max-width:760px;margin:40px auto;line-height:2}h1{font-size:24px}.answer{break-before:page}</style>"
             f"<h1>{html.escape(title)}</h1><p>දිනය: {day.isoformat()}</p>"
             f"<h2>{html.escape(item['q'])}</h2>"
             + "".join(f"<p>{chr(65+i)}. {html.escape(c)}</p>" for i,c in enumerate(item["choices"]))
             + f"<div class='answer'><h2>පිළිතුර</h2><p>{html.escape(correct)}</p><p>{html.escape(item['explanation'])}</p></div>"
             + "<p>මුල් නිර්මාණ පුහුණු ප්‍රශ්නයකි; නිල විභාග පත්‍රයක් නොවේ.</p></html>")
    (output_dir / "printable.html").write_text(paper, encoding="utf-8")
    return message

def publish(message, page_id, token, version="v27.0"):
    message = clean_caption(message + ('' if '@highlight @tag' in message else '\n\n@highlight @tag'))
    check_caption(message)
    message += '\n\nSponsored: https://asiafilm.org/4/d3112ec57056454b827d46eab87de1df'
    validate_blogger_links(message)
    payload = urllib.parse.urlencode({"message":message,"access_token":token}).encode("utf-8")
    request = urllib.request.Request(f"https://graph.facebook.com/{version}/{page_id}/feed",data=payload,method="POST")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:
        # Never echo tokens or query params to logs.
        raise RuntimeError(f"Facebook API rejected post: HTTP {exc.code}; inspect Meta permissions") from None
    if not result.get("id"):
        raise RuntimeError("Facebook did not return a post ID")
    print("Facebook post published:", result["id"])
    # Compare the text returned by Graph API with the original UTF-8 payload.
    # Read-back may be unavailable for some Page tokens; posting must not fail for that reason.
    try:
        query = urllib.parse.urlencode({"fields": "message", "access_token": token})
        url = f"https://graph.facebook.com/{version}/{result['id']}?{query}"
        with urllib.request.urlopen(url, timeout=20) as response:
            saved = json.load(response).get("message")
        if saved is None:
            print("Facebook text verification: message field unavailable.")
        elif unicodedata.normalize("NFC", saved) == unicodedata.normalize("NFC", message):
            print("Facebook text verification: Unicode text matches exactly.")
        else:
            print("Facebook text verification: returned text differs from sent message.")
    except (urllib.error.URLError, ValueError, KeyError):
        print("Facebook text verification: not available with this Page token.")
    return str(result["id"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", help="Asia/Colombo calendar date YYYY-MM-DD; default today's Sri Lanka date")
    parser.add_argument("--output", default="school/output")
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    today = dt.date.fromisoformat(args.date) if args.date else (dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=5,minutes=30)).date()
    message = make_content(today, pathlib.Path(args.output))
    print("Content generated for", today.isoformat())
    if args.publish:
        from crosspost import Crossposter
        q = select(today)
        blog_url, fb_id = Crossposter().publish(
            question=q,
            title=f"පුංචි නැණ මඟ | {today.isoformat()} | දිනපතා ප්‍රශ්නය",
            media_kind="text", media_path=None,
            caption=message, image_info=q,
            version=os.getenv("FB_GRAPH_VERSION", "v27.0"))
        print("Crossposted daily text:", blog_url, fb_id)

if __name__ == "__main__":
    main()
