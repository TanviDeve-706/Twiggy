import re

ALLERGENS = {"peanut": "peanut", "peanuts": "peanut", "groundnut": "peanut", "groundnuts": "peanut", "moongphali": "peanut",
             "dairy": "dairy", "milk": "dairy", "lactose": "dairy", "doodh": "dairy", "gluten": "gluten",
             "soy": "soy", "soya": "soy", "egg": "egg", "eggs": "egg", "anda": "egg", "tree nut": "tree_nut",
             "tree nuts": "tree_nut", "nut": "tree_nut", "nuts": "tree_nut", "shellfish": "shellfish", "prawn": "shellfish", "prawns": "shellfish",
             "jhinga": "shellfish", "cashew": "tree_nut", "cashews": "tree_nut", "kaju": "tree_nut", "almond": "tree_nut",
             "almonds": "tree_nut", "badam": "tree_nut", "walnut": "tree_nut", "walnuts": "tree_nut", "pista": "tree_nut",
             "wheat": "gluten", "maida": "gluten", "मूंगफली": "peanut", "दूध": "dairy"}
OTHERS = re.compile(r"\b(friend|colleague|boss|brother|sister|mom|dad|wife|husband|roommate|dost|he|she|they)\b")

NEW_REQUEST = re.compile(r"\b(something|find|show|order|i want|i'd like|kuch|chahiye|khila|mujhe)\b")

def unreadable_allergy(text: str) -> bool:
    """The user mentions an allergy but no allergen we filter on was recognised."""
    low = text.lower()
    if not re.search(r"allerg|intoleran|एलर्जी", low) or re.search(r"\b(no|not any|koi) (known )?(food )?allerg", low):
        return False
    return not extract_constraints(text)[1]

def combine_constraints(messages):
    """Constraints for one conversation: allergies accumulate; the latest budget, ETA and diet win."""
    budget = eta = diet = None
    found = set()
    for text in messages:
        b, a, e, d = extract_constraints(text)
        # A new food request drops the earlier time limit; follow-ups like 'make it two' keep it.
        if e is None and (b or NEW_REQUEST.search(text.lower())):
            eta = None
        budget, eta, diet = b or budget, e or eta, d or diet
        found.update(a)
    return budget, sorted(found), eta, diet

def extract_constraints(text: str):
    low = text.lower()
    # Explicit currency/budget phrases only. A duration like 'within 30 minutes' is excluded.
    budget = None
    patterns = [r"(?:under|below|less than|budget(?: is| of)?|ke andar|₹)\s*(?:₹|rs\.?|inr)?\s*(\d{2,6})(?!\s*(?:min|mins|minutes?|hrs?|hours?))",
                r"(?:maximum|max|up to)\s*(?:₹|rs\.?|inr)?\s*(\d{2,6})(?!\s*(?:min|mins|minutes?|hrs?|hours?))"]
    for pat in patterns:
        m = re.search(pat, low)
        if m:
            budget = int(m.group(1)); break
    words = "|".join(sorted(map(re.escape, ALLERGENS), key=len, reverse=True))
    item = rf"(?:{words})\b"
    group = rf"{item}(?:\s*(?:,|and|or|&|aur)\s*(?:no\s+)?{item})*"
    cleaned = re.sub(rf"(?:(?:not|never|isn't)\s+allergic|no\s+allergy)\s+to\s+{group}", " ", low)
    patterns = [
        rf"(?:allergic to|allergy to|allergies to|allergy:|\bno|without|avoid|free of|free from|can't eat|cannot eat|\bbina)\s+(?:any\s+)?({group})",
        rf"\b({group})[- ]?(?:free\b|allergy|allergies|se allergy|ki allergy|nahi|mat\b|ke bina)",
    ]
    found = set()
    for pattern in patterns:
        for match in re.finditer(pattern, cleaned):
            found.update(ALLERGENS[w] for w in re.findall(rf"\b(?:{words})\b", match.group(1)))
    eta = None
    m = re.search(r"(?:within|in|under|at most)\s*(\d{1,3})\s*(?:min|mins|minutes?)\b", low)
    if m: eta = int(m.group(1))
    own = " ".join(c for c in re.split(r"[,.;!?]| but ", low) if not OTHERS.search(c))
    own = re.sub(r"\bnot\s+jain\b", " ", own)
    diet = None
    if re.search(r"\b(jain)\b", own): diet = "jain"
    elif re.search(r"\b(eggetarian|eggitarian)\b", own): diet = "eggetarian"
    elif re.search(r"\b(not|isn't|aint)\s+(?:a\s+)?vegetarian\b", own): diet = "nonveg"
    elif re.search(r"\b(non[- ]?veg|non[- ]?vegetarian|nonvegetarian|non vegetarian)\b", own) and not re.search(r"\b(no|without|avoid|don't want)\s+non[- ]?veg\b", own): diet = "nonveg"
    elif re.search(r"\b(vegetarian|veg)\b", own) or re.search(r"\b(no|without|avoid|don't want)\s+non[- ]?veg\b", own): diet = "veg"
    return budget, sorted(found), eta, diet

