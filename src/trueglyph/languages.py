"""Every language TrueGlyph knows: its script and its Tesseract model. Keys are ISO 639-1 codes (ISO 639-3 where a
language has none); the order within a script is the order candidates are tried (most widely used first)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    name: str
    script: str
    ocr: str = ""   # Tesseract model(s)


_TABLE = """
en English Latin eng | es Spanish Latin spa | fr French Latin fra | pt Portuguese Latin por | de German Latin deu
id Indonesian Latin ind | ms Malay Latin msa | vi Vietnamese Latin vie | tr Turkish Latin tur | it Italian Latin ita
pl Polish Latin pol | nl Dutch Latin nld | ro Romanian Latin ron | sw Swahili Latin swa | fil Filipino Latin fil
cs Czech Latin ces | hu Hungarian Latin hun | sv Swedish Latin swe | uz Uzbek Latin uzb | az Azerbaijani Latin aze
yo Yoruba Latin yor | ceb Cebuano Latin ceb | jv Javanese Latin jav | su Sundanese Latin sun
ku Kurdish Latin kmr | da Danish Latin dan | fi Finnish Latin fin | sk Slovak Latin slk | nb Norwegian Latin nor
hr Croatian Latin hrv | bs Bosnian Latin bos | sh Serbo-Croatian Latin srp_latn | sq Albanian Latin sqi
lt Lithuanian Latin lit | sl Slovenian Latin slv | lv Latvian Latin lav | et Estonian Latin est | ca Catalan Latin cat
gl Galician Latin glg | eu Basque Latin eus | af Afrikaans Latin afr | ht Haitian-Creole Latin hat
qu Quechua Latin que | ga Irish Latin gle | cy Welsh Latin cym | is Icelandic Latin isl | mt Maltese Latin mlt
lb Luxembourgish Latin ltz | br Breton Latin bre | oc Occitan Latin oci | co Corsican Latin cos | fy Frisian Latin fry
gd Gaelic Latin gla | fo Faroese Latin fao | mi Maori Latin mri | to Tongan Latin ton | eo Esperanto Latin epo
la Latin Latin lat
ru Russian Cyrillic rus | uk Ukrainian Cyrillic ukr | kk Kazakh Cyrillic kaz | be Belarusian Cyrillic bel
bg Bulgarian Cyrillic bul | sr Serbian Cyrillic srp | ky Kyrgyz Cyrillic kir | tg Tajik Cyrillic tgk
tt Tatar Cyrillic tat | mn Mongolian Cyrillic mon | mk Macedonian Cyrillic mkd
el Greek Greek ell | grc Ancient-Greek Greek grc
hy Armenian Armenian hye | ka Georgian Georgian kat | am Amharic Ethiopic amh | ti Tigrinya Ethiopic tir
he Hebrew Hebrew heb | yi Yiddish Hebrew yid
ar Arabic Arabic ara | fa Persian Arabic fas | ur Urdu Arabic urd | ps Pashto Arabic pus | sd Sindhi Arabic snd
ug Uyghur Arabic uig
syr Syriac Syriac syr | dv Dhivehi Thaana div
hi Hindi Devanagari hin | mr Marathi Devanagari mar | ne Nepali Devanagari nep | sa Sanskrit Devanagari san
bn Bengali Bengali ben | as Assamese Bengali asm | pa Punjabi Gurmukhi pan | gu Gujarati Gujarati guj
or Odia Oriya ori | ta Tamil Tamil tam | te Telugu Telugu tel | kn Kannada Kannada kan | ml Malayalam Malayalam mal
si Sinhala Sinhala sin
th Thai Thai tha | lo Lao Lao lao | km Khmer Khmer khm | my Burmese Myanmar mya
bo Tibetan Tibetan bod | dz Dzongkha Tibetan dzo
zh Chinese Han chi_sim+chi_tra | ja Japanese Kana jpn | ko Korean Hangul kor
chr Cherokee Cherokee chr | iu Inuktitut Canadian_Aboriginal iku
"""
LANGUAGES = {}
for _entry in _TABLE.replace("\n", "|").split("|"):
    if _entry.strip():
        _code, _name, _script, *_ocr = _entry.split()
        LANGUAGES[_code] = Language(_name.replace("-", " "), _script, _ocr[0] if _ocr else "")

ALIASES = {"no": "nb", "nn": "nb", "tl": "fil", "zh-cn": "zh", "zh-tw": "zh", "iw": "he", "in": "id", "kmr": "ku"}


def normalize(code: str | None) -> str | None:
    """'NO', 'pt-BR', 'tl' -> 'nb', 'pt', 'fil' (the codes used for word lists and OCR models)."""
    if not code:
        return code
    code = code.strip().lower().replace("_", "-")
    if code in ALIASES:
        return ALIASES[code]
    return code if code in LANGUAGES else code.split("-")[0] if code.split("-")[0] in LANGUAGES else code


def of_script(script: str) -> tuple:
    return tuple(code for code, lang in LANGUAGES.items() if lang.script == script)
