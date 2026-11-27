"""Unit tests. Each damaged example is a real failure mode measured in the benchmark (engine noted)."""
import json
import subprocess
import sys

import pymupdf
import pytest

from glyphguard import assess, read, repair
from glyphguard.engines import PageInfo
from glyphguard.signals import measure

CLEAN = {  # correct text in many scripts: no signal may fire, no repair may change it
    "en": "All human beings are born free and equal in dignity and rights.",
    "hi": "सभी मनुष्यों को गौरव और अधिकारों के मामले में जन्मजात स्वतन्त्रता और समानता प्राप्त है।",
    "mr": "सर्व मानवी व्यक्ति जन्मतःच स्वतंत्र आहेत व त्यांना समान प्रतिष्ठा व समान अधिकार आहेत.",
    "bn": "সমস্ত মানুষ স্বাধীনভাবে সমান মর্যাদা এবং অধিকার নিয়ে জন্মগ্রহণ করে।",
    "ta": "மனிதப் பிறிவியினர் சகலரும் சுதந்திரமாகவே பிறக்கின்றனர்.",
    "ml": "മനുഷ്യരെല്ലാവരും തുല്യാവകാശങ്ങളോടും അന്തസ്സോടും സ്വാതന്ത്ര്യത്തോടുംകൂടി ജനിച്ചിട്ടുള്ളവരാണ്.",
    "th": "มนุษย์ทั้งหลายเกิดมามีอิสระและเสมอภาคกันในเกียรติศักดิ์และสิทธิ",
    "ar": "يولد جميع الناس أحراراً متساوين في الكرامة والحقوق.",
    "ur": "تمام انسان آزاد اور حقوق و عزت کے اعتبار سے برابر پیدا ہوئے ہیں۔",
    "he": "כל בני האדם נולדו בני חורין ושווים בערכם ובזכויותיהם.",
    "ja": "すべての人間は、生まれながらにして自由であり、かつ、尊厳と権利とについて平等である。",
    "zh": "人人生而自由，在尊严和权利上一律平等。",
    "ko": "모든 인간은 태어날 때부터 자유로우며 그 존엄과 권리에 있어 동등하다.",
    "km": "មនុស្សទាំងអស់កើតមកមានសេរីភាព និងសមភាពក្នុងសិទ្ធិ និងសេចក្ដីថ្លៃថ្នូរ។",
    "my": "လူတိုင်းသည် တူညီ လွတ်လပ်သော ဂုဏ်သိက္ခာဖြင့် လည်းကောင်း၊ တူညီလွတ်လပ်သော အခွင့်အရေးများဖြင့် လည်းကောင်း၊",
}


@pytest.mark.parametrize("lang", sorted(CLEAN))
def test_clean_text_is_trusted_and_left_alone(lang):
    text = CLEAN[lang]
    a = assess(text, lang=lang)
    assert a.trust == "high", (lang, [i.code for i in a.issues])
    assert repair(text, lang).text == text


@pytest.mark.parametrize("damaged,fixed,lang,code", [
    # pypdf / pdfminer: Arabic presentation-form glyph codes instead of letters
    ("ﺍﻟﺴﻼﻡ ﻋﻠﻴﻜﻢ ﻭﺭﺣﻤﺔ ﺍﻟﻠﻪ", "السلام عليكم ورحمة الله", "ar", "presentation_forms"),
    # pypdf / pdfminer: Devanagari pre-base vowel sign in drawing order
    ("में िवचार िकए िबना", "में विचार किए बिना", "hi", "visual_order_vowels"),
    # PyMuPDF: repeated vowel signs (Hindi) and repeated sign sequences (Malayalam)
    ("शिक्षाा संस्थााओं स्कूूलों", "शिक्षा संस्थाओं स्कूलों", "hi", "doubled_vowel_signs"),
    ("അന്തസ്സുംും സ്വാാതന്ത്ര്യംം", "അന്തസ്സും സ്വാതന്ത്ര്യം", "ml", "doubled_vowel_signs"),
])
def test_damage_is_flagged_and_repaired(damaged, fixed, lang, code):
    a = assess(damaged, lang=lang)
    assert a.trust == "low" and code in {i.code for i in a.issues}
    r = repair(damaged, lang)
    assert r.text == fixed
    assert assess(r.text, lang=lang).trust == "high"


def test_reversed_hebrew_is_detected_and_reversed_back():
    good = "כל בני האדם נולדו בני חורין ושווים בערכם ובזכויותיהם"
    bad = good[::-1]  # pdfminer emits visual (left-to-right) order
    assert "reversed_rtl" in {i.code for i in assess(bad, lang="he").issues}
    assert repair(bad, "he").text == good


def test_vertical_cjk_split_per_character_is_rejoined():
    good = "すべての人間は生まれながらにして自由であり"
    vertical = "\n".join(good)  # what PyMuPDF/pdfminer return for vertical Japanese
    assert "cjk_fragmented" in {i.code for i in assess(vertical).issues}
    assert repair(vertical).text == good
    spaced = " ".join(good)  # what docling-parse returns
    assert repair(spaced).text == good


def test_lost_glyphs_are_never_hidden_by_repair():
    text = "ಮಾನವ ಹ\x00\x00ಗಳಗೆ \x00ೕರಿಸಲ\x00ಟ\x00 ಉ\x00ೕಕೆ\x00 ತಿರಸಾ\x00ರಗಳು"  # pypdf, Kannada
    raw = assess(text)
    assert raw.trust == "low" and "lost_glyphs" in {i.code for i in raw.issues}
    fixed = repair(text)
    assert "\x00" not in fixed.text
    assert assess(fixed.text, lasting=raw.issues).trust == "low"  # characters are gone: stays low


def test_no_text_layer_needs_ocr():
    a = assess("", PageInfo(images=1, drawings=0, width=595, height=842))
    assert a.trust == "none" and a.issues[0].code == "no_text_layer"
    assert assess("").trust == "high"  # a blank page is not a problem


def test_wrap_breaks_in_thai_are_joined_only_for_full_lines():
    lines = ["มนุษย์ทั้งหลายเกิดมามีอิสระและเสมอภาคกันในเกียรติศัก", "ดิ์และสิทธิ ต่างมีเหตุผลและมโนธรรม", "ข้อ ๒"]
    m = measure("\n".join(lines)).metrics
    assert m["wrap_breaks_per_k"] > 0
    assert repair("\n".join(lines)).text.splitlines()[0].endswith("ศักดิ์และสิทธิ ต่างมีเหตุผลและมโนธรรม")


@pytest.fixture
def two_page_pdf(tmp_path):
    """Page 1: a real text layer. Page 2: only an image (a 'scan')."""
    path = tmp_path / "doc.pdf"
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((72, 72), "All human beings are born free and equal in dignity and rights. " * 3)
    p2 = doc.new_page()
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 50, 50), False)
    pix.set_rect(pix.irect, (200, 200, 200))
    p2.insert_image(pymupdf.Rect(72, 72, 300, 300), pixmap=pix)
    doc.save(path)
    return path


def test_reader_reports_per_page_trust(two_page_pdf):
    result = read(str(two_page_pdf), ocr=False)
    assert [p.trust for p in result.pages] == ["high", "none"]
    assert result.trust == "none" and result.summary["none"] == 1
    assert result.pages[0].engine == "pymupdf" and "born free" in result.pages[0].text
    assert result.pages[1].issues[0]["code"] == "no_text_layer"


def test_cli_json(two_page_pdf):
    out = subprocess.run([sys.executable, "-m", "glyphguard.cli", "read", str(two_page_pdf), "--json", "--no-ocr"],
                         capture_output=True, timeout=120)
    data = json.loads(out.stdout.decode("utf-8"))
    assert data["trust"] == "none" and [p["trust"] for p in data["pages"]] == ["high", "none"]
