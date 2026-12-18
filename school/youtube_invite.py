"""Parent-facing invitation to the verified education YouTube channel."""
import os
from facebook_identity import verify_page
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
from PIL import ImageDraw
from website_promo import background, branding, text_lines, BLUE, TEAL, INK, YELLOW
from brand_assets import font, latin_font
from font_safety import check_caption

CHANNEL = "https://www.youtube.com/channel/UCQ2EM8DjUfg3WgzB8r6hYDQ?sub_confirmation=1"

def render(path):
    im = background(1080, 1350)
    branding(im)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((70,280,1010,1060),radius=36,fill="white")
    text_lines(d,"දෙමාපියනි, ඔබට ආරාධනා!",font(44,True),TEAL,120,340,840,14,2)
    text_lines(d,"දරුවාගේ ඉගෙනීමට අලුත් මඟක්",font(58,True),INK,120,465,840,20,3)
    text_lines(d,"1 සිට 5 ශ්‍රේණි දක්වා",font(40,True),BLUE,120,740,840,10,2)
    text_lines(d,"පාඩම් සහ ශිෂ්‍යත්ව අභ්‍යාස",font(38),TEAL,120,840,840,10,2)
    d.rounded_rectangle((100,1085,980,1250),radius=30,fill="#cc172b")
    d.text((540,1130),"YouTube",font=latin_font(42,True),fill="white",anchor="mm")
    d.text((540,1200),"SUBSCRIBE",font=latin_font(58,True),fill="white",anchor="mm")
    path.parent.mkdir(parents=True,exist_ok=True)
    im.save(path,optimize=True)

def main():
    day = datetime.now(ZoneInfo("Asia/Colombo")).date()
    marker = "PNM-INVITE-" + day.isoformat()
    caption = ("දෙමාපියනි, ඔබේ දරුවාගේ ඉගෙනීමට පුංචි නැණ මඟ සමඟ එක්වන්න.\n\n"
               "1 සිට 5 ශ්‍රේණිය දක්වා සිංහල පාඩම්, ගණිත පුහුණුව සහ ශිෂ්‍යත්ව අභ්‍යාස නරඹන්න. "
               "අලුත් පාඩම් සඳහා අපගේ YouTube නාලිකාව Subscribe කරන්න.\n\n"
               + CHANNEL + "\n\n#PunchiNenaMaga #SinhalaEducation\n" + marker)
    check_caption(caption)
    path = Path("promo_output/youtube-invite.png")
    render(path)
    path.with_suffix(".txt").write_text(caption,encoding="utf-8")
    if os.getenv("PUBLISH_INVITE") != "true":
        print("Invitation preview only")
        return
    version = os.getenv("FB_GRAPH_VERSION", "v27.0")
    page, token = verify_page(version)
    base = f"https://graph.facebook.com/{version}/{page}"
    headers = {"Authorization": "Bearer " + token}
    params = {"fields":"id,message","limit":100}
    # A successful read is required before posting; never blindly repeat a post.
    for _ in range(5):
        r = requests.get(base+"/published_posts",params=params,headers=headers,timeout=(8,30))
        if not r.ok:
            raise RuntimeError("Facebook duplicate check failed: HTTP "+str(r.status_code))
        data = r.json()
        if any(marker in row.get("message","") for row in data.get("data",[])):
            print("Invitation already published for today")
            return
        cursor = data.get("paging",{}).get("cursors",{}).get("after")
        if not data.get("paging",{}).get("next"):
            break
        if not cursor:
            raise RuntimeError("Invitation history could not be checked")
        params["after"] = cursor
    else:
        # Check only the recent 500 posts, not unbounded historical history.
        pass
    with path.open("rb") as photo:
        r = requests.post(base+"/photos",headers=headers,data={"message":caption},
                          files={"source":photo},timeout=(8,60))
    if not r.ok:
        raise RuntimeError("Facebook invitation rejected: HTTP "+str(r.status_code))
    ident = r.json().get("post_id") or r.json().get("id")
    if not ident:
        raise RuntimeError("Invitation receipt missing; inspect page before retrying")
    path.with_suffix(".receipt.txt").write_text(str(ident),encoding="utf-8")
    print("Facebook invitation accepted:",ident)

if __name__ == "__main__":
    main()
