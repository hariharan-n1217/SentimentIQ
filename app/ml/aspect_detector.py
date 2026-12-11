"""
Aspect-Based Problem Detector
Category-Aware NLP Keyword Mining on Negative Reviews.
Strictly constrains problem extraction to the product's category:
  - Home Decor / Kitchen: Durability/Material Quality, Aesthetics & Finish,
                          Size/Fitting, Mounting/Adhesive, Packaging & Delivery
  - Footwear / Clothing:  Comfort, Size/Fit, Sole Durability, Finishing/Stitching, Grip & Traction
  - Electronics:          Battery, Heating, Display, Camera, Performance, Sound, Build Quality
Never reports electronic issues (e.g. Battery, Heating, Sound) on non-electronic products.
"""
import re
from collections import Counter, defaultdict
from typing import Dict, List

# ── Category-Specific Aspect Taxonomy ─────────────────────────────────────────
CATEGORY_ASPECT_TAXONOMY = {
    "Home Decor": {
        "Durability/Material Quality": [
            "material", "plastic", "quality", "cheap", "brittle", "fragile",
            "broken", "broke", "crack", "cracked", "snap", "snapped", "flimsy",
            "bend", "thin", "sturdy", "durability", "durable", "wood", "metal",
            "piece", "pieces", "damaged"
        ],
        "Aesthetics & Finish": [
            "look", "looks", "colour", "color", "shine", "finish", "finishing",
            "paint", "painted", "faded", "dull", "ugly", "scratched", "scratch",
            "aesthetic", "design", "attractive", "beautiful", "dirty"
        ],
        "Size/Fitting": [
            "size", "small", "tiny", "large", "big", "compact", "dimension",
            "dimensions", "mismatch", "smaller", "larger", "fit", "fitting",
            "space", "capacity"
        ],
        "Mounting/Adhesive": [
            "hook", "hooks", "mounting", "mount", "wall", "stick", "sticker",
            "adhesive", "tape", "nail", "screw", "fall", "falling", "fell",
            "unstick", "hang", "hanger", "holder", "hold", "holding", "fallen"
        ],
        "Packaging & Delivery": [
            "packaging", "package", "box", "delivery", "courier", "arrived",
            "damaged", "broken", "late", "delay", "wrap", "wrapped"
        ],
        "Value for Price": [
            "price", "expensive", "overpriced", "worth", "money", "value",
            "cheap", "cost", "paisa"
        ],
        "Customer Support": [
            "support", "service", "refund", "return", "replacement",
            "seller", "response", "warranty"
        ],
    },
    "Footwear": {
        "Comfort": [
            "comfort", "comfortable", "uncomfortable", "pain", "bite",
            "shoebite", "soft", "hard", "heel", "arch", "insole", "cushion",
            "cushioning", "heavy"
        ],
        "Size/Fit": [
            "size", "fit", "fitting", "tight", "loose", "small", "large",
            "narrow", "wide", "chart", "length", "toes", "toe", "ankle"
        ],
        "Sole Durability": [
            "sole", "durability", "durable", "tear", "torn", "peel",
            "peeling", "broke", "stitch", "stitching", "wear", "bottom",
            "lasting", "paste", "pasting", "glue", "crack", "split"
        ],
        "Finishing/Stitching": [
            "finish", "finishing", "stitch", "stitching", "thread", "lace",
            "laces", "eyelet", "mesh", "leather", "canvas", "synthetic",
            "material", "cloth", "texture"
        ],
        "Grip & Traction": [
            "grip", "slip", "slippery", "sole", "traction", "wet", "skid", "tread"
        ],
        "Delivery & Packaging": [
            "delivery", "shipping", "courier", "package", "packaging",
            "arrived", "damaged", "broken", "late", "box"
        ],
        "Value for Price": [
            "price", "expensive", "overpriced", "value", "cost", "worth",
            "cheap", "paisa"
        ],
        "Customer Support": [
            "support", "service", "refund", "return", "replacement", "warranty"
        ],
    },
    "Electronics": {
        "Battery": [
            "battery", "charge", "charging", "drain", "drains", "power",
            "discharge", "backup", "died", "dead", "plugged"
        ],
        "Heating": [
            "heat", "heating", "hot", "overheat", "overheating", "burn",
            "temperature", "warm", "thermal"
        ],
        "Display": [
            "screen", "display", "lcd", "oled", "pixel", "glitch",
            "flicker", "brightness", "crack", "touch", "responsive"
        ],
        "Camera": [
            "camera", "photo", "picture", "image", "video", "lens",
            "blur", "blurry", "focus", "selfie", "megapixel"
        ],
        "Performance": [
            "slow", "lag", "freeze", "crash", "hang", "stutter",
            "performance", "speed", "processor", "ram", "memory"
        ],
        "Sound & Audio": [
            "sound", "audio", "speaker", "volume", "noise", "mic",
            "microphone", "earphone", "headphone", "headset", "bass", "treble",
            "echo", "static", "crackling", "clarity", "surround"
        ],
        "Comfort & Fit": [
            "comfort", "comfortable", "uncomfortable", "earcup", "earcups",
            "cushion", "padding", "headband", "tight", "heavy", "sweat", "clamp"
        ],
        "Build Quality": [
            "build", "quality", "flimsy", "cheap", "fragile", "sturdy",
            "solid", "body", "frame"
        ],
        "Connectivity": [
            "wifi", "bluetooth", "connection", "network", "signal",
            "connectivity", "internet", "pairing", "sync"
        ],
        "Delivery & Packaging": [
            "delivery", "shipping", "courier", "package", "packaging",
            "arrived", "damaged"
        ],
        "Customer Support": [
            "support", "service", "refund", "return", "replacement", "warranty"
        ],
        "Value for Price": [
            "price", "expensive", "overpriced", "value", "cost", "worth", "money"
        ],
    },
    "General": {
        "Durability & Material": [
            "durability", "durable", "broke", "broken", "crack", "flimsy",
            "quality", "cheap", "material", "plastic", "solid", "sturdy"
        ],
        "Aesthetics & Design": [
            "look", "looks", "finish", "design", "colour", "color", "ugly",
            "paint", "attractive", "style"
        ],
        "Size & Usability": [
            "size", "small", "large", "big", "compact", "fit", "heavy",
            "lightweight", "easy", "difficult"
        ],
        "Delivery & Packaging": [
            "delivery", "shipping", "courier", "package", "packaging",
            "arrived", "damaged", "box"
        ],
        "Customer Support": [
            "support", "service", "refund", "return", "replacement", "warranty"
        ],
        "Value for Price": [
            "price", "expensive", "overpriced", "value", "cost", "worth", "money", "cheap"
        ],
    }
}


def resolve_category_key(category_name: str = "", text_context: str = "") -> str:
    """
    Normalizes arbitrary category names and product titles into a canonical category key:
      - 'Home Decor' (Home, Kitchen, Furniture, Key Holder, Wall, Decor, etc.)
      - 'Footwear' (Shoes, Sneakers, Clothing, Apparel, etc.)
      - 'Electronics' (Mobiles, Laptops, Gadgets, Audio, etc.)
      - 'General'
    """
    cat_lower = (category_name or "").lower()

    # 1. If explicit category is provided, match category name directly
    if any(k in cat_lower for k in ["home", "decor", "kitchen", "furniture"]):
        return "Home Decor"
    if any(k in cat_lower for k in ["shoe", "footwear", "sneaker", "clothing", "apparel"]):
        return "Footwear"
    if any(k in cat_lower for k in ["electronic", "mobile", "phone", "laptop", "audio", "headphone"]):
        return "Electronics"

    # 2. Otherwise inspect the text context / product name
    combined = f"{cat_lower} {text_context}".lower()

    if any(k in combined for k in [
        "shoe", "footwear", "sneaker", "clothing", "apparel", "sandal", "boot",
        "dress", "shirt", "pant", "fashion", "wear", "sock", "heel", "runner",
        "puma", "nike", "adidas", "asian", "campus", "sparx", "crocs", "bata"
    ]):
        return "Footwear"

    if any(k in combined for k in [
        "electronic", "mobile", "phone", "smartphone", "laptop", "computer",
        "headphone", "headset", "earphone", "earbud", "mic", "microphone",
        "gaming", "audio", "speaker", "camera", "tablet", "gadget",
        "charger", "tv", "television", "smartwatch", "watch", "apple", "samsung",
        "sony", "dell", "lenovo", "boat", "oneplus", "nubwo", "hyperx", "razer", "logitech"
    ]):
        return "Electronics"

    if any(k in combined for k in [
        "home decor", "key holder", "wall mount", "wall decor", "deer head",
        "kitchen", "furniture", "curtain", "hanger", "shelf", "mirror",
        "lamp", "painting", "statue", "showpiece", "wall clock", "adhesive hook", "zedzero"
    ]):
        return "Home Decor"

    return "General"


def detect_problems(negative_reviews: List[str], category: str = "", top_n: int = 5) -> List[Dict]:
    """
    Analyse a list of negative review texts and return the top problematic aspects,
    strictly constrained to the product's resolved category.

    Parameters
    ----------
    negative_reviews : List[str]
        List of raw or cleaned negative review texts.
    category : str
        Product category or product name context (e.g. 'Home Decor', 'Electronics', 'Footwear').
    top_n : int
        Number of top aspects to return.

    Returns
    -------
    List[Dict]
        Sorted list: [{"aspect": str, "count": int, "keywords": list, "severity": str}, ...]
    """
    sample_text = " ".join(negative_reviews[:2]) if (not category and negative_reviews) else ""
    cat_key = resolve_category_key(category_name=category, text_context=sample_text)
    taxonomy = CATEGORY_ASPECT_TAXONOMY.get(cat_key, CATEGORY_ASPECT_TAXONOMY["General"])

    aspect_counts: Dict[str, int]             = defaultdict(int)
    aspect_keywords_found: Dict[str, Counter] = defaultdict(Counter)

    for review in negative_reviews:
        tokens = set(_tokenize(review))
        for aspect, kw_list in taxonomy.items():
            matched = tokens & set(kw_list)
            if matched:
                aspect_counts[aspect] += 1
                aspect_keywords_found[aspect].update(matched)

    results = []
    for aspect, count in sorted(aspect_counts.items(), key=lambda x: -x[1])[:top_n]:
        top_kws = [kw for kw, _ in aspect_keywords_found[aspect].most_common(5)]
        results.append({
            "aspect":   aspect,
            "count":    count,
            "keywords": top_kws,
            "severity": _severity(count, len(negative_reviews)),
        })

    return results


def _severity(count: int, total: int) -> str:
    if total == 0:
        return "low"
    pct = count / total
    if pct >= 0.5:
        return "critical"
    elif pct >= 0.25:
        return "high"
    elif pct >= 0.1:
        return "medium"
    return "low"


def _tokenize(text: str) -> List[str]:
    return re.findall(r"\b[a-zA-Z]{2,}\b", text.lower())


def extract_aspects_from_text(text: str, category: str = "") -> List[str]:
    """
    Identify which product aspects are mentioned in a review text,
    strictly restricted to the category domain.
    """
    cat_key = resolve_category_key(category_name=category, text_context=text)
    taxonomy = CATEGORY_ASPECT_TAXONOMY.get(cat_key, CATEGORY_ASPECT_TAXONOMY["General"])

    tokens = set(_tokenize(text))
    mentioned = []
    for aspect, kw_list in taxonomy.items():
        if tokens & set(kw_list):
            mentioned.append(aspect)
    return mentioned
