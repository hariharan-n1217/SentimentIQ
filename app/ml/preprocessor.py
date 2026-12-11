"""
NLP Text Preprocessing Pipeline
Module 3: Text cleaning, tokenisation, typo handling, slang / Tanglish normalization,
missing space recovery, stopword removal, and stemming/lemmatisation.
"""
import re
import unicodedata

import nltk
from nltk.corpus   import stopwords
from nltk.stem     import WordNetLemmatizer, PorterStemmer
from nltk.tokenize import word_tokenize

# ── Ensure NLTK data directories are registered ──────────────────────────────
import os
_extra_nltk = os.path.expanduser("~/AppData/Roaming/nltk_data")
if os.path.exists(_extra_nltk) and _extra_nltk not in nltk.data.path:
    nltk.data.path.insert(0, _extra_nltk)

# ── Singletons ─────────────────────────────────────────────────────────────────
_STOP_WORDS  = set(stopwords.words("english"))
_LEMMATIZER  = WordNetLemmatizer()
_STEMMER     = PorterStemmer()

# Words to keep even if they are stopwords (sentiment-preserving words & slang)
_KEEP_WORDS = {
    "not", "no", "never", "neither", "nor", "without",
    "nothing", "nobody", "nowhere", "hardly", "barely", "scarcely",
    "super", "great", "good", "best", "worst", "waste", "poor",
    "bad", "like", "love", "worth", "fine", "ok", "okay"
}
_EFFECTIVE_STOP_WORDS = _STOP_WORDS - _KEEP_WORDS

# ── Missing Space Expansion Patterns ──────────────────────────────────────────
_MISSING_SPACE_PATTERNS = [
    (re.compile(r"\bworthformoney\b", re.I), "worth for money"),
    (re.compile(r"\bvalueformoney\b", re.I), "value for money"),
    (re.compile(r"\bwasteofmoney\b", re.I), "waste of money"),
    (re.compile(r"\bkaasuwaste\b", re.I), "waste of money"),
    (re.compile(r"\bbatterybackup\b", re.I), "battery backup"),
    (re.compile(r"\bbatteryissue\b", re.I), "battery issue"),
    (re.compile(r"\bbatterydrain\b", re.I), "battery drain"),
    (re.compile(r"\bgoodquality\b", re.I), "good quality"),
    (re.compile(r"\bpoorquality\b", re.I), "poor quality"),
    (re.compile(r"\bbestproduct\b", re.I), "best product"),
    (re.compile(r"\bworstproduct\b", re.I), "worst product"),
    (re.compile(r"\bfastdelivery\b", re.I), "fast delivery"),
    (re.compile(r"\bnotworking\b", re.I), "not working"),
    (re.compile(r"\bsoundquality\b", re.I), "sound quality"),
    (re.compile(r"\bverybad\b", re.I), "very bad"),
    (re.compile(r"\bverygood\b", re.I), "very good"),
    (re.compile(r"\bdonotbuy\b", re.I), "do not buy"),
    (re.compile(r"\bdontbuy\b", re.I), "do not buy"),
    (re.compile(r"\bheatingissue\b", re.I), "heating issue"),
    (re.compile(r"\bheatingproblem\b", re.I), "heating problem"),
    (re.compile(r"\bsuperbproduct\b", re.I), "superb product"),
    (re.compile(r"\bterriblequality\b", re.I), "terrible quality"),
    (re.compile(r"\bawesomeproduct\b", re.I), "awesome product"),
    (re.compile(r"\bworthit\b", re.I), "worth it"),
    (re.compile(r"\bnotworth\b", re.I), "not worth"),
    (re.compile(r"\bnotworthit\b", re.I), "not worth it"),
    (re.compile(r"\bcameraquality\b", re.I), "camera quality"),
    (re.compile(r"\bbuildquality\b", re.I), "build quality"),
    (re.compile(r"\bdisplayquality\b", re.I), "display quality"),
    (re.compile(r"\bstoppedworking\b", re.I), "stopped working"),
    (re.compile(r"\bokproduct\b", re.I), "okay product"),
    (re.compile(r"\baveragephone\b", re.I), "average phone"),
]

# ── Tanglish & Slang Phrase Patterns (Normalized to clean sentiment signals) ──
_SLANG_PHRASE_PATTERNS = [
    # Positive Tanglish & Hinglish phrases
    (re.compile(r"\bsuper\s+ah\s+irukku\b", re.I), "super excellent"),
    (re.compile(r"\bsuper\s+ah\b", re.I), "super excellent"),
    (re.compile(r"\bsupera\s+irukku\b", re.I), "super excellent"),
    (re.compile(r"\bsuperah\b", re.I), "super excellent"),
    (re.compile(r"\bvera\s+level\b", re.I), "top notch outstanding"),
    (re.compile(r"\bveralevel\b", re.I), "top notch outstanding"),
    (re.compile(r"\bromba\s+nalla\s+irukku\b", re.I), "very good excellent"),
    (re.compile(r"\bromba\s+nalla\b", re.I), "very good excellent"),
    (re.compile(r"\bnalla\s+irukku\b", re.I), "very good nice"),
    (re.compile(r"\bnallave\s+irukku\b", re.I), "very good"),
    (re.compile(r"\btharu\s+maru\b", re.I), "amazing fantastic"),
    (re.compile(r"\btharumaru\b", re.I), "amazing fantastic"),
    (re.compile(r"\bworth\s+varma\s+worth\b", re.I), "completely worth it outstanding"),
    (re.compile(r"\bworth\s+varma\b", re.I), "completely worth value"),
    (re.compile(r"\bworthu\s+worthu\b", re.I), "completely worth value"),
    (re.compile(r"\bworthu\b", re.I), "worth"),
    (re.compile(r"\bpaisa\s+vasool\b", re.I), "value for money great"),
    (re.compile(r"\bpaisavasool\b", re.I), "value for money great"),
    (re.compile(r"\bekdum\s+badhiya\b", re.I), "excellent fantastic"),
    (re.compile(r"\bekdum\s+mast\b", re.I), "super great fantastic"),
    (re.compile(r"\bmast\s+product\b", re.I), "super great product"),
    (re.compile(r"\bworth\s+for\s+money\b", re.I), "worth for money value"),
    (re.compile(r"\bbattery\s+backup\b", re.I), "battery backup endurance"),
    (re.compile(r"\bsound\s+blast\b", re.I), "loud powerful sound"),

    # Negative Tanglish & Hinglish phrases
    (re.compile(r"\bwaste\s+da\b", re.I), "terrible waste useless"),
    (re.compile(r"\bwasteda\b", re.I), "terrible waste useless"),
    (re.compile(r"\bkaasu\s+waste\b", re.I), "waste of money useless"),
    (re.compile(r"\bthalaivali\s+da\b", re.I), "terrible headache worst"),
    (re.compile(r"\bthalaivali\b", re.I), "headache worst frustrating"),
    (re.compile(r"\bveena\s+pochu\b", re.I), "completely ruined defective"),
    (re.compile(r"\bveenapochu\b", re.I), "completely ruined defective"),
    (re.compile(r"\bsothappal\b", re.I), "disaster defective terrible"),
    (re.compile(r"\bsothapal\b", re.I), "disaster defective terrible"),
    (re.compile(r"\bromba\s+worst\b", re.I), "terrible awful worst"),
    (re.compile(r"\bromba\s+mosam\b", re.I), "terrible awful worst"),
    (re.compile(r"\bmosam\s+ah\s+irukku\b", re.I), "very bad terrible"),
    (re.compile(r"\bmosama\s+irukku\b", re.I), "very bad terrible"),
    (re.compile(r"\bmosam\b", re.I), "terrible awful"),
    (re.compile(r"\bbakwaas\b", re.I), "rubbish garbage worst"),
    (re.compile(r"\bbakwas\b", re.I), "rubbish garbage worst"),
    (re.compile(r"\bekdum\s+bekar\b", re.I), "completely useless worst"),
    (re.compile(r"\bbekar\b", re.I), "worthless bad"),
    (re.compile(r"\bkachra\b", re.I), "garbage rubbish"),
    (re.compile(r"\bghatiya\b", re.I), "cheap poor worst"),
    (re.compile(r"\bdon'?t\s+buy\s+da\b", re.I), "do not buy terrible avoid"),
    (re.compile(r"\bdon'?t\s+buy\b", re.I), "do not buy avoid"),
    (re.compile(r"\bnikka\s+maatenguthu\b", re.I), "draining fast dead battery"),
    (re.compile(r"\budanjiduchu\b", re.I), "broken cracked defective"),
    (re.compile(r"\bodanji\s+pochu\b", re.I), "broken damaged defective"),

    # Neutral Tanglish & Hinglish phrases
    (re.compile(r"\baverage\s+ah\s+irukku\b", re.I), "average acceptable okay"),
    (re.compile(r"\bsumar\s+ah\s+irukku\b", re.I), "average okay moderate"),
    (re.compile(r"\bsumara\s+irukku\b", re.I), "average okay moderate"),
    (re.compile(r"\bsumar\b", re.I), "average moderate"),
    (re.compile(r"\bparavala\s+da\b", re.I), "decent acceptable okay"),
    (re.compile(r"\bparavala\b", re.I), "decent acceptable okay"),
    (re.compile(r"\bparavaala\b", re.I), "decent acceptable okay"),
    (re.compile(r"\btheek\s+thaak\b", re.I), "average decent fine"),
    (re.compile(r"\btheek\b", re.I), "fine acceptable"),
    (re.compile(r"\bkam\s+chalau\b", re.I), "basic acceptable average"),
    (re.compile(r"\bchalega\b", re.I), "acceptable average fine"),
    (re.compile(r"\bperusa\s+onnum\s+illa\b", re.I), "nothing special average normal"),
    (re.compile(r"\bok\s+ok\b", re.I), "average acceptable"),
    (re.compile(r"\bokok\b", re.I), "average acceptable"),
]

# ── Common Typos & Word-Level Slang Mapping ──────────────────────────────────
_WORD_CORRECTIONS = {
    # Positive words typos
    "awsm": "awesome", "osm": "awesome", "awesom": "awesome", "awsum": "awesome",
    "gud": "good", "vry": "very", "gr8": "great", "supr": "super", "superb": "superb",
    "exclnt": "excellent", "exellent": "excellent", "fantastik": "fantastic",
    "lov": "love", "luvd": "loved", "nyc": "nice", "solid": "solid",
    "sema": "super", "semma": "super", "semaya": "super", "semmaya": "super",
    "mass": "great", "massu": "great", "mast": "great", "badhiya": "great",
    "pakka": "perfect", "worthu": "worth",

    # Negative words typos
    "wrost": "worst", "worstt": "worst", "worrst": "worst", "warst": "worst",
    "terible": "terrible", "terrible": "terrible", "horible": "horrible",
    "pathetik": "pathetic", "pathectic": "pathetic", "defective": "defective",
    "disapointed": "disappointed", "disapointing": "disappointing",
    "dissapointed": "disappointed", "dissapointment": "disappointment",
    "useles": "useless", "usless": "useless", "rubish": "rubbish",
    "borken": "broken", "brak": "broke", "crapy": "crappy",

    # Common tech words typos
    "battrry": "battery", "batry": "battery", "batery": "battery", "bettry": "battery",
    "camra": "camera", "disply": "display", "chargr": "charger", "chrg": "charger",
    "heaphone": "headphone", "headfon": "headphone", "heaphones": "headphones",
    "fone": "phone", "phn": "phone", "qualiti": "quality", "qality": "quality",
    "heting": "heating", "lagy": "laggy", "delivry": "delivery", "dilivery": "delivery",
    "delivary": "delivery", "recieved": "received", "recomended": "recommend",
    "perfomance": "performance", "perfomence": "performance", "exceed": "exceeded",
}

# ── Compiled General Regex Patterns ───────────────────────────────────────────
_RE_URL        = re.compile(r"https?://\S+|www\.\S+")
_RE_HTML       = re.compile(r"<[^>]+>")
_RE_EMOJI      = re.compile(
    "[\U0001F600-\U0001F64F"
    "\U0001F300-\U0001F5FF"
    "\U0001F680-\U0001F6FF"
    "\U0001F700-\U0001F77F"
    "\U0001F780-\U0001F7FF"
    "\U0001F800-\U0001F8FF"
    "\U0001F900-\U0001F9FF"
    "\U0001FA00-\U0001FA6F"
    "\U0001FA70-\U0001FAFF"
    "\U00002702-\U000027B0"
    "\U000024C2-\U0001F251]+",
    flags=re.UNICODE,
)
_RE_NUMBERS    = re.compile(r"\b\d+\b")
_RE_PUNCT      = re.compile(r"[^\w\s]")
_RE_WHITESPACE = re.compile(r"\s+")
_RE_REPEATED   = re.compile(r"(.)\1{2,}")   # e.g. "goooood" -> "good"


# ──────────────────────────────────────────────────────────────────────────────
#  Public API
# ──────────────────────────────────────────────────────────────────────────────

def preprocess(text: str, mode: str = "lemmatize") -> str:
    """
    Enhanced NLP text preprocessing pipeline.
    Handles HTML, URLs, emojis, character repetitions, missing spaces,
    slang / Tanglish normalization, typo corrections, stopwords, and lemmatization.

    Parameters
    ----------
    text : str
        Raw review text.
    mode : str
        "lemmatize" (default) or "stem"

    Returns
    -------
    str
        Cleaned, normalised, and tokenised text (space-joined tokens).
    """
    if not text or not isinstance(text, str):
        return ""

    # 1. Strip URLs & HTML tags
    text = _remove_urls(text)
    text = _remove_html(text)
    text = _remove_emojis(text)

    # 2. Unicode normalization & lowercasing
    text = _normalise_unicode(text)
    text = text.lower()

    # 3. Collapse character repetitions (e.g., 'sooo' -> 'so', 'goood' -> 'good')
    text = _fix_repeated_chars(text)

    # 4. Expand missing spaces (e.g. 'worthformoney' -> 'worth for money')
    text = _expand_missing_spaces(text)

    # 5. Tanglish & slang phrase normalization
    text = _normalize_slang_and_phrases(text)

    # 6. Remove numbers and punctuation
    text = _remove_numbers(text)
    text = _remove_punctuation(text)
    text = _collapse_whitespace(text)

    # 7. Token-level typo correction & stopword removal
    tokens = word_tokenize(text)
    corrected_tokens = [_WORD_CORRECTIONS.get(t, t) for t in tokens]
    filtered_tokens = _remove_stopwords(corrected_tokens)

    # 8. Lemmatization or Stemming
    if mode == "stem":
        final_tokens = [_STEMMER.stem(t) for t in filtered_tokens]
    else:
        final_tokens = [_LEMMATIZER.lemmatize(t) for t in filtered_tokens]

    # Keep tokens with length >= 2
    final_tokens = [t for t in final_tokens if len(t) >= 2]

    return " ".join(final_tokens)


def preprocess_batch(texts: list, mode: str = "lemmatize") -> list:
    """Process a list of raw texts and return a list of cleaned texts."""
    return [preprocess(t, mode) for t in texts]


def get_tokens(text: str) -> list:
    """Return cleaned tokens without joining — useful for aspect mining."""
    cleaned = preprocess(text)
    return cleaned.split()


# Alias for backward compatibility & convenience
clean_text = preprocess


# ──────────────────────────────────────────────────────────────────────────────
#  Internal helpers
# ──────────────────────────────────────────────────────────────────────────────

def _expand_missing_spaces(text: str) -> str:
    """Expands common concatenated e-commerce phrases."""
    for pattern, replacement in _MISSING_SPACE_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def _normalize_slang_and_phrases(text: str) -> str:
    """Maps informal Tanglish, Hinglish, and internet expressions to clear sentiment signals."""
    for pattern, replacement in _SLANG_PHRASE_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def _remove_urls(text: str) -> str:
    return _RE_URL.sub(" ", text)


def _remove_html(text: str) -> str:
    return _RE_HTML.sub(" ", text)


def _remove_emojis(text: str) -> str:
    return _RE_EMOJI.sub(" ", text)


def _normalise_unicode(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def _fix_repeated_chars(text: str) -> str:
    """Reduces 3 or more repeated characters down to 1 or 2."""
    return _RE_REPEATED.sub(r"\1\1", text)


def _remove_numbers(text: str) -> str:
    return _RE_NUMBERS.sub(" ", text)


def _remove_punctuation(text: str) -> str:
    return _RE_PUNCT.sub(" ", text)


def _collapse_whitespace(text: str) -> str:
    return _RE_WHITESPACE.sub(" ", text).strip()


def _remove_stopwords(tokens: list) -> list:
    return [t for t in tokens if t not in _EFFECTIVE_STOP_WORDS]
