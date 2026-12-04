# policies for student usernames and display names

import re
import unicodedata

# words nobody can use to pass as the system or staff (usernames and names)
RESERVED = (
    "admin",
    "system",
    "notification",
    "alert",
    "moderator",
    "support",
    "helpdesk",
    "webmaster",
)

# using two or more of these together looks like the product itself (prohibited)
BRAND_WORDS = ("smart", "campus", "assistant")

PROFANITY_STEMS = (
    "fuck",
    "shit",
)

PROFANITY_WORDS = {
    "ass",
    "asshole",
    "bastard",
    "bitch",
    "bullshit",
    "cunt",
    "dick",
    "motherfucker",
    "piss",
    "porn",
    "pussy",
}

# "1" is ambiguous (i or l), so it is tried both ways in _variants()
LEET = str.maketrans(
    {
        "0": "o",
        "1": "i",
        "3": "e",
        "4": "a",
        "5": "s",
        "7": "t",
        "@": "a",
        "!": "i",
        "$": "s",
        "+": "t",
        "(": "c",
        "<": "c",
        "|": "i",
        "\u20ac": "e",
    }
)

# look-alike Cyrillic and Greek letters
CONFUSABLES = str.maketrans(
    {
        "\u0430": "a",
        "\u0435": "e",
        "\u043e": "o",
        "\u0440": "p",
        "\u0441": "c",
        "\u0443": "y",
        "\u0445": "x",
        "\u0456": "i",
        "\u0455": "s",
        "\u0458": "j",
        "\u04bb": "h",
        "\u043a": "k",
        "\u043c": "m",
        "\u043d": "h",
        "\u0442": "t",
        "\u03bf": "o",
        "\u03b1": "a",
        "\u03b5": "e",
        "\u03b9": "i",
        "\u03ba": "k",
        "\u03bd": "v",
        "\u03c1": "p",
        "\u03c4": "t",
        "\u03c5": "u",
        "\u03c7": "x",
    }
)

BRAND_MESSAGE = "Can't use two or more of the words smart, campus or assistant together"
RESERVED_MESSAGE = "Contains a reserved word (such as admin or system)"


def _fold(value: str) -> str:
    # case-fold, drop accents and invisible characters, map look-alike letters
    text = unicodedata.normalize("NFKD", value).casefold()
    text = "".join(
        char
        for char in text
        if not unicodedata.combining(char) and unicodedata.category(char) != "Cf"
    )

    return text.translate(CONFUSABLES)


def _squash(text: str) -> str:
    # e.g. "aaadmin" -> "admin"
    return re.sub(r"(.)\1+", r"\1", text)


def _variants(value: str) -> list[str]:
    # checks variants like leetspeak
    folded = _fold(value)
    ones = ({**LEET, ord("1"): "i"}, {**LEET, ord("1"): "l"})

    return [folded, *(folded.translate(table) for table in ones)]


def _letters(text: str) -> str:
    return re.sub(r"[^a-z]", "", text)


def _compact_forms(value: str) -> set[str]:
    forms = {_letters(text) for text in _variants(value)}

    return forms | {_squash(form) for form in forms}


def _token_forms(value: str) -> set[str]:
    forms = {token for text in _variants(value) for token in re.findall(r"[a-z]+", text)}

    return forms | {_squash(form) for form in forms}


def _words_in(forms: set[str], words: tuple[str, ...]) -> set[str]:
    return {word for word in words if any(word in form or _squash(word) in form for form in forms)}


def _reserved_name_word(value: str) -> bool:

    forms = _token_forms(value) | _compact_forms(value)
    words = RESERVED + tuple(_squash(word) for word in RESERVED)

    return any(form.startswith(word) or form.endswith(word) for form in forms for word in words)


def _brand_mix(value: str) -> bool:
    return len(_words_in(_compact_forms(value), BRAND_WORDS)) >= 2


def validate_display_name(value: str) -> str:
    if _reserved_name_word(value):
        raise ValueError(RESERVED_MESSAGE)

    if _brand_mix(value):
        raise ValueError(BRAND_MESSAGE)

    return value


def validate_full_name(first_name: str, last_name: str) -> None:
    if _brand_mix(f"{first_name} {last_name}"):
        raise ValueError(BRAND_MESSAGE)


def validate_student_username(value: str) -> str:
    folded = _fold(value)
    translated = folded.translate(LEET)
    compact = _letters(translated)

    if _words_in(_compact_forms(value), RESERVED):
        raise ValueError("Username contains a reserved phrase")

    if _brand_mix(value):
        raise ValueError(BRAND_MESSAGE)

    tokens = set(re.findall(r"[a-z]+", translated))
    tokens.update(re.findall(r"[a-z]+", folded))

    without_suffix = re.sub(
        r"[0-9]+$",
        "",
        folded,
    ).translate(LEET)

    tokens.add(_letters(without_suffix))

    if (
        any(word in compact for word in PROFANITY_STEMS)
        or compact in PROFANITY_WORDS
        or tokens & PROFANITY_WORDS
    ):
        raise ValueError("Username contains inappropriate language, please choose another")

    return value


# very common password parts, checked after leetspeak so "P@ssw0rd" counts as "password"
WEAK_PASSWORD_PARTS = (
    "password",
    "passw0rd",
    "qwerty",
    "letmein",
    "welcome",
    "iloveyou",
    "changeme",
    "123456",
    "abc123",
    "admin",
    "student",
    "campus",
)


def _alnum_forms(value: str) -> set[str]:
    return {re.sub(r"[^a-z0-9]", "", text) for text in _variants(value)}


def weak_password_reason(password: str) -> str | None:
    forms = _alnum_forms(password)

    if any(part in form for part in WEAK_PASSWORD_PARTS for form in forms):
        return "Password is too common, choose something less predictable"

    return None
