"""French text normalization helpers for TTS."""

from __future__ import annotations

import re
from typing import Literal

NormalizeMode = Literal["auto", "readable", "code"]

_VALID_MODES: set[str] = {"auto", "readable", "code"}

_MONTHS = {
    1: "janvier",
    2: "février",
    3: "mars",
    4: "avril",
    5: "mai",
    6: "juin",
    7: "juillet",
    8: "août",
    9: "septembre",
    10: "octobre",
    11: "novembre",
    12: "décembre",
}

_DIGIT_WORDS = {
    "0": "zéro",
    "1": "un",
    "2": "deux",
    "3": "trois",
    "4": "quatre",
    "5": "cinq",
    "6": "six",
    "7": "sept",
    "8": "huit",
    "9": "neuf",
}

_UNDER_17 = {
    0: "zéro",
    1: "un",
    2: "deux",
    3: "trois",
    4: "quatre",
    5: "cinq",
    6: "six",
    7: "sept",
    8: "huit",
    9: "neuf",
    10: "dix",
    11: "onze",
    12: "douze",
    13: "treize",
    14: "quatorze",
    15: "quinze",
    16: "seize",
}

_TENS = {
    20: "vingt",
    30: "trente",
    40: "quarante",
    50: "cinquante",
    60: "soixante",
}

_GROUP_SEP_CHARS = " .\u00A0\u202F"

_DATE_RE = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)")
_TIME_RE = re.compile(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)")
_CURRENCY_RE = re.compile(
    rf"(?<!\w)([-+]?\d{{1,3}}(?:[{_GROUP_SEP_CHARS}]\d{{3}})*|[-+]?\d+)(?:,(\d{{1,2}}))?\s*(€|\$)"
)
_PERCENT_RE = re.compile(r"(?<!\w)([-+]?\d+(?:[.,]\d+)?)\s*%")
_TEMP_RE = re.compile(r"(?<!\w)([-+]?\d+(?:[.,]\d+)?)\s*°\s*c\b", flags=re.IGNORECASE)
_ACRONYM_NUMBER_RE = re.compile(r"\b([A-Z]{2,5})\s+(\d{2,6})(?:\s+([A-Z]{2,12}))?\b")
_KEYWORD_CODE_NUMBER_RE = re.compile(
    r"\b(code|id|identifiant|ref|réf|serial|serie|série)\s*[:#-]?\s*(\d{5,})\b",
    flags=re.IGNORECASE,
)
_ALNUM_CODE_RE = re.compile(
    r"\b(?=[A-Za-z0-9_/-]*\d)(?:[A-Za-z0-9]+(?:[-_/][A-Za-z0-9]+)+|(?=[A-Za-z0-9]*[A-Za-z])[A-Za-z0-9]+)\b"
)
_NUMBER_RE = re.compile(
    rf"(?<![\w-])([-+]?\d{{1,3}}(?:[{_GROUP_SEP_CHARS}]\d{{3}})*|[-+]?\d+)(?![\w-])"
)


def normalize(text: str, mode: NormalizeMode = "auto") -> str:
    """Normalize French text for TTS rendering."""
    normalized_mode = mode.lower().strip()
    if normalized_mode not in _VALID_MODES:
        raise ValueError(f"Unsupported mode: {mode}")

    output = _prepare_text(text)
    output = _DATE_RE.sub(_replace_date, output)
    output = _TIME_RE.sub(_replace_time, output)
    output = _CURRENCY_RE.sub(_replace_currency, output)
    output = _TEMP_RE.sub(_replace_temperature, output)
    output = _PERCENT_RE.sub(_replace_percent, output)
    output = _replace_symbol_fallbacks(output)

    if normalized_mode in {"auto", "code"}:
        output = _ACRONYM_NUMBER_RE.sub(
            lambda match: _replace_acronym_number(match, normalized_mode),
            output,
        )
        output = _KEYWORD_CODE_NUMBER_RE.sub(_replace_keyword_code_number, output)
        output = _ALNUM_CODE_RE.sub(
            lambda match: _replace_alnum_code(match, normalized_mode),
            output,
        )

    output = _NUMBER_RE.sub(lambda match: _replace_number(match, normalized_mode), output)
    return _cleanup_text(output)


def _prepare_text(text: str) -> str:
    return text.replace("\u00A0", " ").replace("\u202F", " ")


def _cleanup_text(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    cleaned = re.sub(r"\s+([,;:.!?])", r"\1", cleaned)
    cleaned = re.sub(r"([,;:.!?])(?=[^\s])", r"\1 ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned.lower()


def _replace_date(match: re.Match[str]) -> str:
    day = int(match.group(1))
    month = int(match.group(2))
    year = int(match.group(3))
    if not (1 <= day <= 31 and month in _MONTHS):
        return match.group(0)
    return f"{number_to_french(day)} {_MONTHS[month]} {number_to_french(year)}"


def _replace_time(match: re.Match[str]) -> str:
    hour = int(match.group(1))
    minute = int(match.group(2))

    hour_word = "une" if hour == 1 else number_to_french(hour)
    hour_label = "heure" if hour == 1 else "heures"
    minute_word = number_to_french(minute)
    return f"{hour_word} {hour_label} {minute_word}"


def _replace_currency(match: re.Match[str]) -> str:
    major_raw = match.group(1)
    minor_raw = match.group(2) or ""
    symbol = match.group(3)

    major_value = _parse_grouped_int(major_raw)
    abs_major = abs(major_value)
    sign_prefix = "moins " if major_value < 0 else ""

    major_words = _number_or_digits(abs_major)

    minor_value = int(minor_raw) if minor_raw else 0
    has_minor = minor_raw != "" and minor_value > 0

    singular = abs_major == 1 and not has_minor
    unit = "euro" if symbol == "€" else "dollar"
    if not singular:
        unit = f"{unit}s"

    parts = [f"{sign_prefix}{major_words}", unit]
    if has_minor:
        parts.append(_number_or_digits(minor_value))
    return " ".join(parts)


def _replace_temperature(match: re.Match[str]) -> str:
    raw_number = match.group(1)
    number_words = _decimal_number_to_words(raw_number)
    numeric_value = float(raw_number.replace(",", "."))
    degree_word = "degré" if abs(numeric_value) == 1.0 else "degrés"
    return f"{number_words} {degree_word} celsius"


def _replace_percent(match: re.Match[str]) -> str:
    raw_number = match.group(1)
    number_words = _decimal_number_to_words(raw_number)
    return f"{number_words} pour cent"


def _replace_symbol_fallbacks(text: str) -> str:
    output = re.sub(r"°\s*c", " degrés celsius", text, flags=re.IGNORECASE)
    output = output.replace("%", " pour cent")
    output = output.replace("€", " euro")
    output = output.replace("$", " dollar")
    return output


def _replace_acronym_number(match: re.Match[str], mode: str) -> str:
    acronym = match.group(1)
    digits = match.group(2)
    suffix = match.group(3) or ""

    acronym_words = " ".join(char.lower() for char in acronym)

    if mode == "code":
        number_words = _digits_to_words(digits)
    else:
        number_value = int(digits)
        if number_value <= 9999:
            number_words = number_to_french(number_value)
        elif number_value >= 100000:
            number_words = _digits_to_words(digits)
        else:
            number_words = str(number_value)

    if suffix:
        return f"{acronym_words} {number_words} {suffix.lower()}"
    return f"{acronym_words} {number_words}"


def _replace_keyword_code_number(match: re.Match[str]) -> str:
    keyword = match.group(1).lower()
    digits = match.group(2)
    return f"{keyword} {_digits_to_words(digits)}"


def _replace_alnum_code(match: re.Match[str], mode: str) -> str:
    token = match.group(0)
    if mode == "auto" and not _looks_like_code_token(token):
        return token
    return _normalize_code_token(token, mode)


def _replace_number(match: re.Match[str], mode: str) -> str:
    raw_value = match.group(1)
    value = _parse_grouped_int(raw_value)
    abs_value = abs(value)

    if abs_value <= 9999:
        words = number_to_french(abs_value)
    elif mode == "code" and abs_value >= 100000:
        words = _digits_to_words(str(abs_value))
    else:
        return str(value)

    if value < 0:
        return f"moins {words}"
    return words


def _parse_grouped_int(raw: str) -> int:
    compact = raw.strip()
    for sep in _GROUP_SEP_CHARS:
        compact = compact.replace(sep, "")
    if compact.startswith("+"):
        compact = compact[1:]
    return int(compact)


def _number_or_digits(value: int) -> str:
    if value <= 999_999_999:
        return number_to_french(value)
    return _digits_to_words(str(value))


def _decimal_number_to_words(raw: str) -> str:
    number = raw.strip()
    sign_prefix = ""
    if number.startswith("-"):
        sign_prefix = "moins "
        number = number[1:]
    elif number.startswith("+"):
        number = number[1:]

    separator = "," if "," in number else "." if "." in number else ""
    if not separator:
        value = int(number)
        return f"{sign_prefix}{_number_or_digits(value)}"

    integer_raw, fractional_raw = number.split(separator, 1)
    integer_value = int(integer_raw) if integer_raw else 0
    integer_words = _number_or_digits(integer_value)

    fractional_digits = "".join(char for char in fractional_raw if char.isdigit())
    if not fractional_digits:
        return f"{sign_prefix}{integer_words}"

    fraction_words = " ".join(_DIGIT_WORDS[digit] for digit in fractional_digits)
    return f"{sign_prefix}{integer_words} virgule {fraction_words}"


def _digits_to_words(digits: str) -> str:
    return " ".join(_DIGIT_WORDS[digit] for digit in digits if digit.isdigit())


def _looks_like_code_token(token: str) -> bool:
    has_digit = any(char.isdigit() for char in token)
    has_alpha = any(char.isalpha() for char in token)
    has_separator = any(char in "-_/" for char in token)
    return has_digit and (has_alpha or has_separator)


def _normalize_code_token(token: str, mode: str) -> str:
    pieces: list[str] = []
    for chunk in re.split(r"[-_/]", token):
        if not chunk:
            continue
        pieces.extend(_normalize_code_chunk(chunk, mode))
    return " ".join(pieces)


def _normalize_code_chunk(chunk: str, mode: str) -> list[str]:
    if chunk.isdigit():
        return _normalize_code_digits(chunk, mode)
    if chunk.isalpha():
        return _normalize_code_letters(chunk, mode)

    parts: list[str] = []
    for match in re.finditer(r"[A-Za-z]+|\d+", chunk):
        fragment = match.group(0)
        if fragment.isdigit():
            parts.extend(_normalize_code_digits(fragment, mode))
        else:
            parts.extend(_normalize_code_letters(fragment, mode))
    return parts


def _normalize_code_letters(fragment: str, mode: str) -> list[str]:
    if (mode == "code" and len(fragment) <= 3) or (
        fragment.isupper() and len(fragment) <= 3
    ):
        return [char.lower() for char in fragment]
    return [fragment.lower()]


def _normalize_code_digits(fragment: str, mode: str) -> list[str]:
    if mode == "code" or len(fragment) >= 5:
        return [_DIGIT_WORDS[digit] for digit in fragment]

    value = int(fragment)
    if value <= 9999:
        return [number_to_french(value)]
    return [_digits_to_words(fragment)]


def number_to_french(value: int) -> str:
    """Convert an integer to French words."""
    if value < 0:
        return f"moins {number_to_french(-value)}"
    if value < 100:
        return _under_hundred(value)
    if value < 1000:
        return _under_thousand(value)
    if value < 1_000_000:
        return _under_million(value)
    if value < 1_000_000_000:
        millions = value // 1_000_000
        remainder = value % 1_000_000
        if millions == 1:
            head = "un million"
        else:
            head = f"{number_to_french(millions)} millions"
        if remainder == 0:
            return head
        return f"{head} {number_to_french(remainder)}"
    return _digits_to_words(str(value))


def _under_hundred(value: int) -> str:
    if value < 17:
        return _UNDER_17[value]
    if value < 20:
        return f"dix-{_UNDER_17[value - 10]}"
    if value < 70:
        tens_value = (value // 10) * 10
        unit = value % 10
        tens_word = _TENS[tens_value]
        if unit == 0:
            return tens_word
        if unit == 1:
            return f"{tens_word} et un"
        return f"{tens_word}-{_under_hundred(unit)}"
    if value < 80:
        remainder = value - 60
        if remainder == 11:
            return "soixante et onze"
        return f"soixante-{_under_hundred(remainder)}"

    remainder = value - 80
    if remainder == 0:
        return "quatre-vingts"
    return f"quatre-vingt-{_under_hundred(remainder)}"


def _under_thousand(value: int) -> str:
    hundreds = value // 100
    remainder = value % 100

    if hundreds == 0:
        return _under_hundred(remainder)

    if hundreds == 1:
        head = "cent"
    else:
        head = f"{_UNDER_17[hundreds]} cent"

    if remainder == 0 and hundreds > 1:
        head = f"{head}s"

    if remainder == 0:
        return head
    return f"{head} {_under_hundred(remainder)}"


def _under_million(value: int) -> str:
    thousands = value // 1000
    remainder = value % 1000

    if thousands == 0:
        return _under_thousand(remainder)

    if thousands == 1:
        head = "mille"
    else:
        head = f"{number_to_french(thousands)} mille"

    if remainder == 0:
        return head
    return f"{head} {_under_thousand(remainder)}"
