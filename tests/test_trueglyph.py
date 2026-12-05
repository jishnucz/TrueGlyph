"""Unit tests. Each damaged example is a real failure mode measured in the benchmark (engine noted)."""
import json
import subprocess
import sys

import pymupdf
import pytest

from trueglyph import Reader, assess, read, repair
from trueglyph.engines import PageInfo
from trueglyph.signals import measure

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
    assert assess("", PageInfo(images=0, drawings=0, width=595, height=842)).trust == "high"  # a blank page is fine
    assert assess("").trust == "none"  # but bare empty text has nothing to trust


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
    out = subprocess.run([sys.executable, "-m", "trueglyph.cli", "read", str(two_page_pdf), "--json", "--no-ocr"],
                         capture_output=True, timeout=120)
    data = json.loads(out.stdout.decode("utf-8"))
    assert data["trust"] == "none" and [p["trust"] for p in data["pages"]] == ["high", "none"]


def test_reader_reads_updated_pdf(two_page_pdf):
    reader = Reader(ocr=False)
    assert "born free" in reader.read(two_page_pdf).text
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), "Everyone has the right to education.")
        doc.save(two_page_pdf)
    result = reader.read(two_page_pdf)
    assert len(result.pages) == 1
    assert "right to education" in result.text


def test_read_rejects_an_image_named_pdf(tmp_path):
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 50, 50), False)
    pix.clear_with(255)
    path = tmp_path / "image.pdf"
    path.write_bytes(pix.tobytes("png"))
    with pytest.raises(ValueError, match="not a readable PDF"):
        read(path, ocr=False)


def test_check_reports_unreadable_input(tmp_path):
    from trueglyph.cli import main
    with pytest.raises(SystemExit, match="Cannot read"):
        main(["check", str(tmp_path)])


def test_confident_garbage_is_never_trusted():
    """Regression: a Sinhala scan OCR'd with the Arabic model produced nonsense Arabic that was rated 'high'."""
    garbage = ("جعاعبعص ت5 قشددمدہ لصدموةلمصارتقف وق رہ 5و دک 3ٹ قضرق لصم ونا تدقف سره دم وی عو تيع ھچ جرف "
               "آدت ادے اصفة هت مقت ") * 4
    a = assess(garbage, ocr_confidence=18.0)
    codes = {i.code for i in a.issues}
    assert a.trust == "low" and {"few_known_words", "ocr_low_confidence"} <= codes


def test_pdfminer_cid_placeholders_are_lost_glyphs():
    """Regression: pdfminer writes '(cid:79)' for unmapped glyphs; the letters c-i-d once passed as Latin text."""
    text = "V(cid:79)(cid:86)E(cid:68)Zc(cid:80)E(cid:87)Fc (cid:79)PV(cid:87)PUc(cid:92)P(cid:85)Gc " * 5
    a = assess(text)
    assert a.trust == "low" and "lost_glyphs" in {i.code for i in a.issues}
    assert "(cid:" not in repair(text).text


# ---------------------------------------------------------------- Latin-script (English, French...) defects

def test_english_extraction_defects_are_found_and_fixed():
    text = ("The ﬁnancial infor-\nmation in this re-\nport is S U M M A R Y and the Thequickbrownfox jumped "
            "over the lazy dog. ") * 3
    a = assess(text, lang="en")
    assert {"ligatures", "hyphen_breaks", "glued_words", "letter_spaced"} <= {i.code for i in a.issues}
    fixed = repair(text, "en").text
    assert "The financial information in this report is SUMMARY and the The quick brown fox" in fixed
    assert assess(fixed, lang="en").trust == "high"


def test_compounds_are_never_split_or_flagged():
    german = "Die Donaudampfschifffahrtsgesellschaft und die Bundesverfassungsgerichtsentscheidung. " * 3
    assert assess(german, lang="de").trust == "high"
    assert repair(german, "de").text == german


def test_real_hyphenated_words_survive():
    text = ("A well-\nknown state-of-the-art method. " * 5)
    fixed = repair(text, "en").text
    assert "well-known" in fixed or "well-\nknown" in fixed  # never 'wellknown'
    assert "wellknown" not in fixed


def test_scanned_pages_are_read_with_ocr(tmp_path):
    """Image-only pages (a 'scan'): OCR settles the model on the first page, the rest run in parallel."""
    from trueglyph.engines import Tesseract
    if not Tesseract().available():
        pytest.skip("Tesseract not installed")
    text_pdf = pymupdf.open()
    for n in range(3):
        text_pdf.new_page().insert_text((72, 100), f"Page {n + 1}: everyone has the right to education.",
                                        fontsize=20)
    scan = pymupdf.open()
    for page in text_pdf:  # rasterise: the new PDF has no text layer at all
        pix = page.get_pixmap(dpi=200)
        p = scan.new_page(width=page.rect.width, height=page.rect.height)
        p.insert_image(p.rect, pixmap=pix)
    path = tmp_path / "scan.pdf"
    scan.save(path)
    result = read(str(path), lang="en")
    assert [p.engine.startswith("tesseract") for p in result.pages] == [True, True, True]
    assert all("right to education" in p.text for p in result.pages)
    assert all(p.trust in ("high", "medium") for p in result.pages)


def test_ocr_words_in_unspaced_scripts_are_joined_by_gap():
    # Tesseract returns Thai clusters as separate 'words'; only a wide gap is a real space. Latin keeps its spaces.
    from trueglyph.engines import tsv_text
    head = "level\tpage\tblock\tpar\tline\tword\tleft\ttop\twidth\theight\tconf\ttext"
    rows = [head, "4\t1\t1\t1\t1\t0\t0\t0\t500\t60\t-1\t",
            "5\t1\t1\t1\t1\t1\t0\t0\t40\t30\t90\tสิทธิ", "5\t1\t1\t1\t1\t2\t45\t0\t40\t30\t90\tมนุษย",
            "5\t1\t1\t1\t1\t3\t125\t0\t40\t30\t90\tและ", "5\t1\t1\t1\t1\t4\t170\t0\t40\t30\t90\tby",
            "5\t1\t1\t1\t1\t5\t215\t0\t40\t30\t90\tthe"]
    text, conf = tsv_text("\n".join(rows))
    assert text == "สิทธิมนุษย และ by the" and conf == 90


def test_latin_inside_chinese_is_not_garble():
    a = assess("联合国大会一九四八年十二月十日第217A(III)号决议通过并颁布。" * 5)
    assert "mixed_script_garble" not in {i.code for i in a.issues} and a.trust == "high"


def test_confident_ocr_in_a_language_without_word_list_is_not_rejected():
    # Marathi (no word list) read confidently is not 'garbage' just because it is not Hindi
    marathi = ("सर्व मानवी व्यक्ति जन्मतःच स्वतंत्र आहेत व त्यांना समान प्रतिष्ठा व समान अधिकार आहेत. त्यांना "
               "विचारशक्ति व सदसद्विवेकबुद्धि लाभलेली आहे व त्यांनी एकमेकांशी बंधुत्वाच्या भावनेने आचरण करावे. ") * 3
    assert assess(marathi, ocr_confidence=93.0).trust in ("high", "medium")
    assert assess(marathi, ocr_confidence=40.0).trust == "low"


def test_scanned_body_under_a_typed_header_is_read(tmp_path):
    """A page whose text layer is only a short typed header over a scanned body must not pass as that header."""
    from trueglyph.engines import Tesseract
    if not Tesseract().available():
        pytest.skip("Tesseract not installed")
    body = pymupdf.open()
    page = body.new_page()
    for k in range(8):
        page.insert_text((72, 160 + 30 * k), "Everyone has the right to education and to freedom of thought.",
                         fontsize=14)
    pix = page.get_pixmap(dpi=200)
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_image(p.rect, pixmap=pix)
    p.insert_text((72, 60), "Universal Declaration", fontsize=12)  # the only real text on the page
    path = tmp_path / "mixed.pdf"
    doc.save(path)
    result = read(str(path), lang="en")
    assert result.pages[0].engine.startswith("tesseract")
    assert result.pages[0].text.count("right to education") >= 6


def test_reference_lists_and_code_are_not_garbled_text():
    refs = ("[36] Maxime Oquab, Timothee Darcet, Theo Moutakanni, Huy V. Vo, Marc Szafraniec, Vasil Khalidov, "
            "Pierre Fernandez, Daniel Haziza, Francisco Massa, Alaaeldin El-Nouby. DINOv2: Learning robust visual "
            "features without supervision. TMLR, 2024.\n") * 4
    code = ('{"caller_id": "p01", "reservation_id": "r_17", "party_size": 4, "requested_by": "p02", '
            '"last_transaction_id": "t_0042", "business_state": "confirmed"} the call returns the reservation.\n') * 6
    for text in (refs, code):
        assert "few_known_words" not in {i.code for i in assess(text).issues}


def test_bad_inputs_get_clear_errors(tmp_path):
    from trueglyph.cli import main
    bad = tmp_path / "bad.pdf"
    bad.write_text("not a pdf")
    locked = tmp_path / "locked.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "secret")
    doc.save(locked, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="pw", owner_pw="ow")
    for path, words in [(tmp_path / "missing.pdf", "No such file"), (bad, "not a readable PDF"),
                        (locked, "password-protected")]:
        with pytest.raises(SystemExit) as e:
            main(["read", str(path), "--no-ocr"])
        assert words in str(e.value.code)
    one = tmp_path / "one.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Everyone has the right to education.")
    doc.save(one)
    with pytest.raises(SystemExit) as e:
        main(["read", str(one), "--no-ocr", "--pages", "5"])
    assert "no page 5" in str(e.value.code)
    with pytest.raises(SystemExit):  # argparse rejects reversed ranges instead of reading every page
        main(["read", str(one), "--no-ocr", "--pages", "2-1"])
    assert assess("   \n ").trust == "none"


def test_repaired_text_is_judged_on_what_it_now_is():
    # stale issues do not outlive a successful repair; lost glyphs always do (their markers are deleted by repair)
    from trueglyph.assess import Issue
    clean = "Everyone has the right to education and to freedom of thought and conscience. " * 4
    stale = [Issue("few_known_words", "severe", 0.3, "", False), Issue("lost_glyphs", "severe", 5, "", False),
             Issue("vowel_clash", "severe", 3, "", False)]
    codes = {i.code for i in assess(clean, lasting=stale).issues}
    assert codes == {"lost_glyphs", "vowel_clash"}


def test_ocr_models_are_found_in_the_working_directory(tmp_path, monkeypatch):
    from trueglyph.engines import Tesseract
    (tmp_path / ".tessdata").mkdir()
    monkeypatch.delenv("TRUEGLYPH_TESSDATA", raising=False)
    monkeypatch.chdir(tmp_path)
    assert Tesseract().tessdata == tmp_path / ".tessdata"


def test_bundled_word_lists_cover_languages_without_wordfreq():
    from trueglyph import lexicon
    marathi = "सर्व मानवी व्यक्ति जन्मतःच स्वतंत्र आहेत व त्यांना समान प्रतिष्ठा व समान अधिकार आहेत. " * 4
    assert lexicon.supported("mr") and lexicon.validity(marathi, "mr") > 0.8
    # Malayalam chillu letters match in either encoding
    assert lexicon.zipf("അവന്‍", "ml") == lexicon.zipf("അവൻ", "ml") > 0
    # clean Marathi read confidently by OCR is now 'high', not held back for lack of a word list
    assert assess(marathi, ocr_confidence=93.0).trust == "high"


def test_model_contest_tries_the_guess_first_and_stops_at_a_clear_winner(monkeypatch):
    r = Reader(ocr=False)
    tried = []
    monkeypatch.setattr(r.tess, "models", lambda: {"eng", "tha", "mya", "khm"})
    monkeypatch.setattr(r, "_crop_score", lambda path, i, m: tried.append(m) or {"khm": 0.54, "mya": 0.3}.get(m, 0.1))
    assert r._model_contest("x.pdf", 0, "Khmer") == ("khm", 0.54) and tried == ["khm"]
    tried.clear()  # no clear winner: every model is tried and the best kept
    monkeypatch.setattr(r, "_crop_score", lambda path, i, m: tried.append(m) or {"mya": 0.45}.get(m, 0.1))
    assert r._model_contest("x.pdf", 0, None) == ("mya", 0.45) and len(tried) == 4


def test_split_word_repair_never_joins_across_a_sentence_end():
    text = "ਇਹ ਗੱਲ ਸਹੀ ਹੈ। ਇਸ ਲਈ ਸਭ ਨੂੰ ਪਤਾ ਹੈ। " * 3
    assert "।ਇਸ" not in repair(text, "pa").text


def test_scripts_without_spaces_are_checked_by_segmenting_with_the_dictionary():
    import random
    from trueglyph import lexicon
    thai = "โดยที่การยอมรับนับถือเกียรติศักดิ์ประจำตัว และสิทธิเท่าเทียมกันและโอนมิได้ของบรรดาสมาชิกทั้ง" * 3
    letters = list(thai)
    random.Random(1).shuffle(letters)
    assert lexicon.validity(thai, "th") > 0.8 > 0.4 > lexicon.validity("".join(letters), "th")


# --- every language: a language without a word list is not 'damaged'; one with a list is identified ---------------
ASTURIAN = ("Visto que la llibertá, la xusticia y la paz en mundu sofítense na reconocencia de la dignidá intrínseca y "
            "de los drechos iguales y inayenables de tolos miembros que formen la familia humana; Visto que desconocer o "
            "facer de menos los drechos humanos foi la causa d'actos xabaces y dañibles pa la conciencia de la "
            "humanidá, y que se proclamó, comu aspiración cimera del home, el llogru d'un mundu")
CZECH = ("že uznání přirozené důstojnosti a rovných a nezcizitelných práv členů lidské rodiny je základem svobody, "
         "spravedlnosti a míru ve světě, že zneuznání lidských práv a pohrdání jimi vedlo k barbarským činům, "
         "urážejícím svědomí lidstva, a že vybudování světa, ve kterém lidé, zbavení strachu a nouze, se budou těšit "
         "svobodě projevu a přesvědčení, bylo prohlášeno za nejvyšší cíl lidu")
KHMER_LEGACY = ("nHEcgGMBI TsSn³rYmmYy sþIGMBIsiTi§mnusS nigesrIPaBCamUldæan- TaMgLay EdlrdæCasmaCik)anebþCaJcitþGnuvtþbBaØtþi "
                "énFmμnuBaØshRbCaCati[)ansMerc. esckþIRbkasenH TTYlsÁal;esckþIéføfñÚrCab;BIkMeNIt nigsiTi§esμIPaBKña "
                "nigsiT§iminGaclk; dUr epÞr b¤dkhUt)anrbs;mnusSCati TaMgGs; edayKμankarEbgEck. ry³eBleRcInqñaM")


def test_language_without_a_word_list_is_not_called_damaged():
    pytest.importorskip("wordfreq")
    a = assess(ASTURIAN)
    assert a.trust == "medium" and [i.code for i in a.issues] == ["unknown_language"]
    assert assess(ASTURIAN, lang="ast").trust != "low"  # a hint without a list changes nothing


def test_language_with_a_word_list_is_identified_among_many():
    pytest.importorskip("wordfreq")
    a = assess(CZECH)
    assert a.lang == "cs" and a.trust == "high"


def test_legacy_font_garble_is_still_flagged_in_any_language():
    a = assess(KHMER_LEGACY)
    assert a.trust == "low" and "few_known_words" in [i.code for i in a.issues]


def test_language_hints_are_normalised():
    from trueglyph.languages import normalize
    assert [normalize(c) for c in ("pt-BR", "NO", "tl", "zh_CN", "xx")] == ["pt", "nb", "fil", "zh", "xx"]


def test_words_keep_their_vowel_marks():
    from trueglyph.lexicon import tokens
    assert tokens("مُحَمَّد שָׁלוֹם ދިވެހި") == ["مُحَمَّد", "שָׁלוֹם", "ދިވެހި"]


def test_missing_ocr_models_are_fetched_safely(tmp_path, monkeypatch):
    from trueglyph import engines
    monkeypatch.setattr(engines, "MODEL_CACHE", tmp_path)
    assert not engines._cached_model("../../etc/passwd")      # never reaches the URL or the file system
    monkeypatch.setenv("TRUEGLYPH_NO_DOWNLOAD", "1")
    assert not engines._cached_model("syr") and not list(tmp_path.iterdir())
    src = tmp_path / "installed"
    src.mkdir()
    (src / "abc.traineddata").write_bytes(b"x" * 200_000)
    assert engines._cached_model("abc", src) and (tmp_path / "abc.traineddata").exists()  # copied, not fetched
