"""Fresh, original illustrated maths practice. No reused external photograph."""
from datetime import date
import hashlib
import random
from pathlib import Path
from PIL import Image, ImageDraw
from brand_assets import font, latin_font, logo
from font_safety import draw_mixed, mixed_width
from facebook_card import wrap, validate_card

START = date(2026, 12, 8)
PALETTES = (
    ("#163b70","#e9f5ff","#1a8db0","#ffd66b"),
    ("#482769","#fff0fa","#ad3979","#ffbf76"),
    ("#12574c","#e6fff4","#249b7c","#ffc954"),
    ("#793729","#fff3e4","#d06539","#f8d778"),
    ("#233c85","#f2efff","#7357bf","#fbcf69"),
    ("#14566e","#e9fbfa","#179eae","#f4ba58"),
)

def question_for(day, slot):
    if not 0 <= slot < 5:
        raise ValueError("Unknown practice slot")
    # The date/slot pair determines a unique number pair, not a recycled bank item.
    serial = (day - START).days * 5 + slot
    if serial < 0:
        raise ValueError("New practice begins December 8, 2026")
    a, b = 12 + serial % 48, 2 + serial // 48
    kind = (day.toordinal() + slot) % 6
    if kind == 0:
        q = f"පොත් {a} බැගින් ඇති පෙට්ටි {b}ක පොත් කීයක් තිබේද?"
        answer, topic, visual = a*b, "ගුණ කිරීම", [str(a), "×", str(b)]
        explanation = f"{a} × {b} = {answer}."
    elif kind == 1:
        q = f"මල් {a+b}ක් අතරින් {b}ක් දුන්නා. ඉතිරි මල් කීයද?"
        answer, topic, visual = a, "අඩු කිරීම", [str(a+b), "−", str(b)]
        explanation = f"{a+b} − {b} = {answer}."
    elif kind == 2:
        q = f"රුපියල් {a} බැගින් පැන්සල් {b}ක් මිලදී ගත් විට මුළු මුදල කීයද?"
        answer, topic, visual = a*b, "මුදල්", [str(a), "×", str(b)]
        explanation = f"රු. {a} × {b} = රු. {answer}."
    elif kind == 3:
        q = f"සෙ.මී. {a} සහ සෙ.මී. {b} දිග පටි දෙකක මුළු දිග කීයද?"
        answer, topic, visual = a+b, "දිග මැනීම", [str(a), "+", str(b)]
        explanation = f"{a} + {b} = {answer} සෙ.මී."
    elif kind == 4:
        q = f"{a}, {a+b}, {a+2*b}, ... ඊළඟ සංඛ්‍යාව කුමක්ද?"
        answer, topic, visual = a+3*b, "සංඛ්‍යා රටා", [str(a), str(a+b), str(a+2*b), "?"]
        explanation = f"සෑම පියවරකම {b}ක් එකතු වේ. {a+2*b} + {b} = {answer}."
    else:
        q = f"පැන්සල් {a*b}ක් සමාන කණ්ඩායම් {b}කට බෙදූ විට එක් කණ්ඩායමකට කීයක් ලැබේද?"
        answer, topic, visual = a, "බෙදීම", [str(a*b), "÷", str(b)]
        explanation = f"{a*b} ÷ {b} = {answer}."
    options = [answer, answer+1, answer+3, answer-1]
    random.Random(serial+371).shuffle(options)
    return {"grade":5,"topic":topic,"q":q,"choices":list(map(str,options)),
            "answer":options.index(answer),"explanation":explanation,
            "visual":visual,"design_kind":kind,"serial":serial,
            "content_date":day.isoformat()}

def render_card(q, target):
    dark, pale, accent, gold = PALETTES[q["design_kind"]]
    canvas = Image.new("RGB",(1080,1350),dark)
    d = ImageDraw.Draw(canvas)
    rng = random.Random(q["serial"]+808)
    # Unique original pattern geometry and a subject-specific visual diagram.
    for i in range(24):
        x,y = rng.randrange(1080),rng.randrange(1350)
        r = rng.randrange(12,95)
        d.ellipse((x-r,y-r,x+r,y+r),outline=accent,width=3)
    d.rounded_rectangle((46,42,1034,1308),radius=48,fill=pale)
    d.rounded_rectangle((46,42,1034,250),radius=48,fill=dark)
    mark=logo(170).resize((120,120))
    canvas.paste(mark,(86,85),mark if mark.mode=="RGBA" else None)
    draw_mixed(d,(230,88),"පුංචි නැණ මඟ",font(53,True),"white")
    draw_mixed(d,(230,160),"5 ශ්‍රේණිය - "+q["topic"],font(36,True),gold)
    qface=font(48,True)
    lines=wrap(d,q["q"],qface,850)
    if len(lines)>4:
        qface=font(40,True);lines=wrap(d,q["q"],qface,850)
    if len(lines)>4 or any(mixed_width(d,x,qface)>850 for x in lines):
        raise ValueError("Question does not fit")
    for i,line in enumerate(lines):
        draw_mixed(d,(105,300+i*57),line,qface,dark)
    items=q["visual"]; step=840//len(items)
    for i,v in enumerate(items):
        x=120+i*step
        bounds=(x,580,x+step-24,755)
        if q["design_kind"] in (0,2,5):
            d.rounded_rectangle(bounds,radius=24,fill=accent if i%2==0 else gold)
        elif q["design_kind"] in (1,4):
            d.ellipse(bounds,fill=accent if i%2==0 else gold)
        else:
            d.rectangle(bounds,fill=accent if i%2==0 else gold)
            for tick in range(1,5):
                xx=x+tick*(step-24)/5
                d.line((xx,580,xx,600),fill=dark,width=3)
        face=latin_font(57,True)
        while d.textlength(v,font=face)>step-36 and face.size>24:
            face=latin_font(face.size-3,True)
        d.text((x+(step-24)/2,665),v,font=face,fill="white" if i%2==0 else dark,anchor="mm")
    for i,v in enumerate(q["choices"]):
        x=110+(i%2)*455;y=825+(i//2)*130
        d.rounded_rectangle((x,y,x+405,y+105),radius=23,fill="white",outline=accent,width=3)
        d.text((x+202,y+52),f"{chr(65+i)}) {v}",font=latin_font(48,True),fill=dark,anchor="mm")
    d.rounded_rectangle((105,1140,975,1240),radius=26,fill=dark)
    draw_mixed(d,(142,1164),"පිළිතුර සිතා බලන්න",font(43,True),"white")
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    canvas.save(target,optimize=True)
    validate_card(target)
    return target

def generate(day, folder, slot):
    q=question_for(day,slot)
    return q,render_card(q,Path(folder)/"fresh-practice.png")
