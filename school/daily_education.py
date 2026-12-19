"""Run one daily curriculum slot with the existing publication safeguards."""
import argparse
import html
import json
import os
import random
import urllib.request
from datetime import date
from pathlib import Path

from crosspost import Crossposter, DuplicateContent, today_in_sri_lanka, verified_facebook_permalink
from curriculum_bank import SUBJECTS, get_questions
from curriculum_pages import SITE, heading
from daily_papers import rows_for_day
from supplementary_questions import COURSES, SUPPLEMENTARY_SUBJECTS
from puzzle_posts import generate, facebook_caption
from fresh_practice import START as FRESH_START, generate as fresh_generate
from video_cta import append_outro
from youtube_shorts import build_metadata, upload


def paper(day, *, folder=None, publish=False):
    courses = [(grade, subject) for grade in range(1, 6) for subject in SUBJECTS]
    elapsed = (day - date(2026, 11, 26)).days
    slot = elapsed % 17
    supplementary = elapsed >= 0 and slot in (2, 9)
    if supplementary:
        grade, subject = COURSES[(2, 9).index(slot)]
    else:
        index = slot - sum(slot > extra for extra in (2, 9)) if elapsed >= 0 else day.toordinal() % len(courses)
        grade, subject = courses[index]
    bank = [q for q in get_questions() if q["grade"] == grade and q["subject"] == subject]
    if supplementary:
        question = rows_for_day(day, grade, subject)[0]
        subject_name = SUPPLEMENTARY_SUBJECTS[subject]
        title = f"{grade} ශ්‍රේණිය – {subject_name}"
    else:
        question = bank[(day.toordinal() // len(courses)) % len(bank)]
        subject_name = SUBJECTS[subject]
        title = heading(grade, subject)
    base = f"{SITE}downloads/grade-{grade}-{subject}"
    urls = [f"{base}-{kind}.pdf" for kind in ("paper", "answers")]
    if supplementary:
        urls = []
    if folder is not None:
        from daily_papers import publish_pdfs, render_pdfs
        paths = render_pdfs(folder, day, grade, subject, title)
        if publish:
            urls = publish_pdfs(day, paths)
        else:
            print("Rendered dated PDFs:", *(str(path) for path in paths))
            if supplementary:
                urls = [path.name for path in paths]
    downloads = ""
    if urls:
        downloads = (f'<p><a href="{urls[0]}" download>ප්‍රශ්න පත්‍රය බාගන්න (PDF)</a></p>'
                     f'<p><a href="{urls[1]}" download>පිළිතුරු පත්‍රය බාගන්න (PDF)</a></p>')
    body = f"""<section lang="si"><h2>{title}</h2>
<p>{day.year} දෛනික පුහුණුව. පුංචි නැණ මඟ මුල් නිර්මාණ අභ්‍යාස පත්‍රය සහ වෙනම පිළිතුරු පත්‍රය.</p>
{downloads}
<h3>අද අමතර ප්‍රශ්නය</h3><p>{html.escape(question["q"])}</p>
<details><summary>පිළිතුර බලන්න</summary><p>{html.escape(question["choices"][question["answer"]])}</p>
<p>{html.escape(question["explanation"])}</p></details>
<h3>නිල 5 ශ්‍රේණි ශිෂ්‍යත්ව සම්පත්</h3>
<ul>
<li>2018 · <a href="https://e-thaksalawa.moe.gov.lk/lcms/mod/resource/view.php?id=12828">I ප්‍රශ්න පත්‍රය</a> · <a href="https://e-thaksalawa.moe.gov.lk/lcms/mod/resource/view.php?id=12833">II ප්‍රශ්න පත්‍රය</a> · <a href="https://e-thaksalawa.moe.gov.lk/lcms/mod/resource/view.php?id=12846">I පිළිතුරු</a> · <a href="https://e-thaksalawa.moe.gov.lk/lcms/mod/resource/view.php?id=12848">II පිළිතුරු</a></li>
<li>2019 · <a href="https://e-thaksalawa.moe.gov.lk/lcms/mod/resource/view.php?id=12942">I සහ II ප්‍රශ්න පත්‍ර</a> · <a href="https://e-thaksalawa.moe.gov.lk/lcms/mod/resource/view.php?id=12984">I සහ II පිළිතුරු</a></li>
<li><a href="https://www.doenets.lk/downloads">විභාග දෙපාර්තමේන්තුවේ නිල බාගැනීම්</a></li>
<li><a href="https://www.doenets.lk/evaluationreports">නිල ලකුණු දීමේ පටිපාටි සහ ඇගයීම් වාර්තා</a></li></ul></section>"""
    return title, body, urls, [f"Grade {grade}", subject_name, "Practice papers", str(day.year)]


def verify_pdf(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        if response.read(5) != b"%PDF-":
            raise RuntimeError(f"Download did not return a PDF: {url}")
    print("Verified PDF:", url)


# Keep existing article/receipt identities for historical dates.
SHORT_CUTOVER = date(2026, 12, 20)


def daily_short_question(day):
    if day < SHORT_CUTOVER:
        from quiz_topics import select
        return select(day, offset=3)
    batch, position = divmod((day - SHORT_CUTOVER).days, 8)
    children, each = 2 + position, 5 + batch
    total = children * each
    options = [each, each - 1, each + 2, each + 3]
    random.Random(day.toordinal()).shuffle(options)
    return {
        "grade": 5, "topic": "බෙදීම",
        "q": f"පැන්සල් {total}ක් ළමයින් {children} දෙනෙකුට සමානව බෙදුවොත් එක් අයෙකුට කීයක් ලැබේද?",
        "choices": list(map(str, options)), "answer": options.index(each),
        "explanation": f"{total} ÷ {children} = {each}",
    }


def publish_youtube(slot, day, title, question, original, folder, blog):
    if os.getenv("YOUTUBE_UPLOAD_ENABLED", "").lower() != "true":
        print("YouTube upload disabled by repository configuration")
        return None
    privacy = os.getenv("YOUTUBE_PRIVACY", "private").strip() or "private"
    if privacy not in {"private", "unlisted", "public"}:
        raise RuntimeError("Invalid YouTube privacy setting")
    if privacy != "private" and os.getenv("YOUTUBE_PUBLICATION_REVIEWED", "").lower() != "true":
        print("YouTube public upload blocked: owner review required; keeping rendered video and continuing other destinations")
        return {"status": "publication_review_required", "privacy": privacy}
    if slot == "short":
        meta = build_metadata(question, day, privacy=privacy, offset=0)
        if day >= SHORT_CUTOVER:
            marker = f"PNM-DAILY-QUIZ-{day:%Y%m%d}"
            snippet = meta["snippet"]
            snippet["description"] = snippet["description"].replace(meta["_marker"], marker)
            meta["_marker"] = marker
        meta["snippet"]["description"] += "\n\n" + blog
        movie = append_outro(original, "youtube", "school")
    else:
        marker = f"PNM-LESSON-{day:%Y%m%d}" + ("-BONUS" if slot == "lesson-bonus" else "")
        meta = {
            "_marker": marker,
            "snippet": {"title": title, "description": f"පුංචි නැණ මඟ සිංහල පාඩම\n{blog}\nදෙමාපියනි, තවත් පාඩම් සඳහා අපගේ නාලිකාව Subscribe කරන්න.\n{marker}",
                        "categoryId": "27", "defaultLanguage": "si", "defaultAudioLanguage": "si"},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": True},
        }
        movie = original
    return upload(movie, meta, folder)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("slot", choices=("image", "short", "paper", "quiz", "quiz-bonus", "image-bonus", "image-extra", "lesson", "lesson-bonus"))
    parser.add_argument("--date", type=date.fromisoformat, default=today_in_sri_lanka())
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    day, slot = args.date, args.slot
    folder = Path("school/output/daily") / slot
    folder.mkdir(parents=True, exist_ok=True)
    receipt_path = folder / "receipt.json"
    receipt = {"date": day.isoformat(), "slot": slot, "publish_requested": args.publish}
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    body = labels = image_info = question = media = original = None
    kind = "text"
    if slot in {"image", "quiz", "quiz-bonus", "image-bonus", "image-extra"} and day >= FRESH_START:
        practice_slot = {"image":0, "image-bonus":1, "quiz":2, "quiz-bonus":3, "image-extra":4}[slot]
        question, media = fresh_generate(day, folder, practice_slot)
        title = f"අලුත් පුහුණු ප්‍රශ්නය {question['serial'] + 1} – {question['topic']}"
        caption, kind = question["q"] + "\n\n" + "\n".join(f"{chr(65+i)}) {choice}" for i,choice in enumerate(question["choices"])), "photo"
    elif slot == "image":
        from visual_quiz import ITEMS, START, select, draw_card
        if (day - START).days < len(ITEMS) * 2:
            question = image_info = select(day)
            media = folder / "educational-image.png"
            draw_card(question, media)
        else:
            question, media = generate(day, folder, variant=1)
        title, caption, kind = "අද පින්තූර ප්‍රශ්නය", question["q"], "photo"
    elif slot in {"quiz", "quiz-bonus"}:
        bonus = slot == "quiz-bonus"
        question, media = generate(day, folder, variant=int(bonus))
        title = f"බුද්ධි පරීක්ෂණ ගැටලුව {question['question_number']}"
        if bonus:
            title = "අමතර " + title
        caption, kind = facebook_caption(question), "photo"
    elif slot == "short":
        from quiz_reel_renderer import render_quiz_video
        question = daily_short_question(day)
        original = render_quiz_video(question, folder)
        media = append_outro(original, "facebook", "school")
        title, caption, kind = "සිංහල කෙටි වීඩියෝ ප්‍රශ්නය", question["q"], "video"
    elif slot == "paper":
        title, body, urls, labels = paper(day, folder=folder, publish=args.publish)
        for url in urls:
            if url.startswith("https://"):
                verify_pdf(url)
        receipt["pdfs"] = urls
        caption = title + " ප්‍රශ්න පත්‍රය සහ පිළිතුරු PDF දෙකම නොමිලේ ලබාගන්න."
    else:
        from teaching_video import lesson, render, mathematics_lesson
        if slot == "lesson-bonus":
            topic, scenes = mathematics_lesson(day, bonus=True)
            subject = "ගණිතය"
            topic = "අමතර පුහුණුව – " + topic
        else:
            topic, subject, scenes = lesson(day)
        lesson_label = "සිංහල ගණිත පාඩම" if subject == "ගණිතය" else "සිංහල පාඩම"
        title, kind = f"{topic} {lesson_label}", "video"
        caption = f"{topic} උදාහරණ සහ පුහුණු ප්‍රශ්න සමඟ ඉගෙන ගනිමු."
        body = "<h2>" + html.escape(title) + "</h2>" + "".join(
            f"<h3>{html.escape(scene[0])}</h3><p>{html.escape(scene[1])}</p>" for scene in scenes
        )
        labels = [subject, "සිංහල පාඩම්", "Teaching video"]
        original = media = render(scenes, folder / "render")
    if body:
        (folder / "blogger-preview.html").write_text(body, encoding="utf-8")
    if not args.publish:
        receipt["rendered"] = True
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        print("Preview complete. No social publishing was requested.")
        return
    for name in ("FB_PAGE_ID", "FB_PAGE_ACCESS_TOKEN"):
        os.environ[name] = os.getenv(name, "").strip()
    version = os.getenv("FB_GRAPH_VERSION", "v27.0")
    title = f"පුංචි නැණ මඟ | {day} | {title}"
    try:
        blog, fb_id = Crossposter().publish(
            question=question, title=title, media_kind=kind, media_path=media,
            caption=caption, image_info=image_info, version=version, body=body, labels=labels)
    except DuplicateContent:
        receipt["status"] = "duplicate_skipped"
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        print("Previously used question or picture skipped; no crosspost sent.")
        return
    receipt.update(blogger=blog, facebook_id=fb_id)
    receipt["facebook_url"] = verified_facebook_permalink(
        fb_id, os.environ["FB_PAGE_ACCESS_TOKEN"].strip(), version, kind)
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    if original:
        try:
            receipt["youtube"] = publish_youtube(slot, day, title, question, original, folder, blog)
        except Exception as exc:
            receipt["youtube"] = {"status": "upload_error", "error": type(exc).__name__}
            print("YouTube upload requires inspection:", type(exc).__name__)
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    if os.getenv("PUNCHI_BUFFER_API_KEY", "").strip():
        from daily_tiktok import mirror_slot
        receipt["tiktok"] = mirror_slot(slot, day, folder, title, caption, question, media, original, blog)
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False))
    if isinstance(receipt.get("youtube"), dict) and receipt["youtube"].get("status") == "upload_error":
        raise RuntimeError("YouTube upload failed; other destination receipts retained")


if __name__ == "__main__":
    main()
