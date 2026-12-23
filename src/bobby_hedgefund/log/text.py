"""Checks on written text before it becomes a log line (docs/decisions/0004 point 2, 0007 point 6, 0009 point 5).

Three things are taken out of free text and sealed, so that a public line never has to be changed afterwards:
1. a quote that is too long (copied from a source file);
2. anything from prices: a sentence with a share price, a market value, a figure per share, or something worked
   out from a price (a rise or fall, a ratio, "trades below its cash");
3. any other amount of money that no filing of the company the text is about states (a filing of another company
   does not count: on a day with many filings almost any amount would be in one of them);
plus keys, e-mail addresses and paths of the home folder, which are kept nowhere.

The patterns can miss an unusual wording. The agents are told the rules too, and in doubt the check seals.
The fields that say what was decided (fund, company, action, size, fill rule) are never touched.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from .private import PrivateNames
from .seal import Sealed

WINDOW = 8  # a copied run is found from 8 words in a row on
LONG_QUOTE = 40  # more than this many copied words in a row is a long quote
SHORT_QUOTE = 15  # more than two copies of more than this many words is too much quoting as well
SHORT_QUOTES_ALLOWED = 2
REMOVED = "[removed]"
SEALED = "[sealed]"

_WORD = re.compile(r"[A-Za-z0-9]+")
# A sentence ends at . ! or ? followed by a space or the end, or at a line break. A point inside a number or an
# address (1.5x, $4.20) does not end one, and neither does the point of a usual abbreviation.
_SENTENCE_END = re.compile(r"[.!?]+(?=\s|$)|\n")
_ABBREVIATIONS = frozenset(
    [
        "approx",
        "ca",
        "vs",
        "etc",
        "eg",
        "ie",
        "e.g",
        "i.e",
        "inc",
        "corp",
        "co",
        "ltd",
        "dr",
        "mr",
        "mrs",
        "ms",
        "prof",
        "fig",
        "no",
        "nos",
        "est",
        "al",
        "cf",
        "incl",
        "excl",
        "resp",
        "viz",
        "jan",
        "feb",
        "mar",
        "apr",
        "jun",
        "jul",
        "aug",
        "sep",
        "sept",
        "oct",
        "nov",
        "dec",
        "st",
        "vol",
        "ph",
    ]
)
_UNITS = {
    "thousand": 10**3,
    "k": 10**3,
    "million": 10**6,
    "mm": 10**6,
    "mn": 10**6,
    "m": 10**6,
    "billion": 10**9,
    "bn": 10**9,
    "b": 10**9,
    "trillion": 10**12,
}
_NUMBER = r"\d[\d,]{0,24}(?:\.\d+)?"  # with an end to its length, or a long row of figures takes very long
_UNIT = r"(?:thousand|million|billion|trillion|bn|mm|mn|m|k|b)"
_MONEY = re.compile(
    rf"(?:US\$|\$|USD\s?|EUR\s?|€|£)\s?(?P<a>{_NUMBER})(?:\s?(?P<au>{_UNIT})\b)?"
    rf"|\b(?P<b>{_NUMBER})\s?(?:(?P<bu>{_UNIT})\s)?(?:US\s)?(?:dollars?|USD|euros?|EUR)\b",
    re.IGNORECASE,
)
# An amount written without a currency ("peak sales of 2B", "300M in cash"): money when the sentence is about money.
# "424B" is the SEC's form name for a prospectus, not 424 billion (pilot: sealed on five days).
_BARE_AMOUNT = re.compile(
    rf"\b(?!424B\b)(?P<a>{_NUMBER})\s?(?P<au>thousand|million|billion|trillion|bn|mm|mn|M|B|K)\b(?P<b>)(?P<bu>)"
)
_MONEY_TALK = re.compile(
    r"\b(?:sales|revenues?|cash|market|cap|worth|rais(?:e|ed|es|ing)|funding|financing|costs?|pric\w*|deals?"
    r"|milestones?|upfront|royalt\w+|debt|loans?|burn|spend\w*|income|loss(?:es)?|profits?|budget|valu\w+|paid|pays?"
    r"|payments?|proceeds|offering|runway|expenses?|grant)\b",
    re.IGNORECASE,
)
# Wordings that say something about a price or a market value.
_PRICE = re.compile(
    r"per[\s-]share|\d\s?(?:dollars?|USD|cents?)?\s?a share\b|per ADS|share price|stock price"
    r"|price of the (?:share|stock)|price target|target price"
    r"|market[\s-]value|market[\s-]cap|\bmkt\.? cap|capitali[sz]ation|valuation|valued at|enterprise value"
    r"|(?:negative|positive|low|high)\s+EV\b|\bEV\s?/"
    r"|trad(?:es|ed|ing) (?:at|below|above|near|under|around|for)|priced at|closing price|opening price"
    r"|closed at|opened at|52[\s-]week|all[\s-]time (?:high|low)"
    r"|(?:below|above|under|less than|more than|discount to|premium to|times|multiple of|relative to|versus|vs\.?)"
    r" (?:its |the |net )*cash"
    r"|price[\s-]to[\s-]|\b(?:upside|downside)\b|pric(?:ing|ed|es) in\b|\bis pricing\b"
    r"|market (?:is )?(?:implies|implying|assum\w+|expects?)"
    r"|\b(?:XBI|IBB|URTH|IWDA)\b",
    re.IGNORECASE,
)
# The value of a whole company in other words than "market value" (review of 2026-12-23): such a figure can lie
# close to an amount in a filing, so tracing alone would let it through.
# Only an amount counts, not any figure: "the merger closes at the latest on 30 June 2027" is no value.
_NUMBER_WORDS = (
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen"
    r"|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|half|several|few)"
)
_IN_WORDS = (
    rf"\b(?:a\s+)?{_NUMBER_WORDS}(?:[\s-]+(?:and\s+|a\s+)?{_NUMBER_WORDS}){{0,4}}[\s-]+(?:a\s+)?(?:million|billion)\b"
)
_WORDED_MONEY = re.compile(_IN_WORDS + r"(?:\s+(?:US\s)?(?:dollars?|euros?))?", re.IGNORECASE)
# What the short names in the patterns below stand for.
_PARTS = {
    "<amount>": (
        r"(?:(?:US\s?)?[$€£]\s?\d|\b(?:USD|EUR)\s?\d|\b\d[\d,.]{0,20}[\s-]?(?:million|billion|bn|mm|mn|m|b)\b"
        rf"|\b\d[\d,.]{{0,20}}\s(?:dollars|euros)\b|{_IN_WORDS}|\ba\s+billion\b)"
    ),
    "<company>": r"(?:company|business|firm|enterprise|group|biotech|drugmaker|developer)",
    "<the>": r"(?:the|this|that|its|a|an)\s+(?:whole\s+|entire\s+)?",
    "<is>": (
        r"(?:(?:is|was|are|be|being|remains?|now|currently|today|still|only|just|about|roughly|could|would|may|might"
        r"|should|will)\s+){0,4}"
    ),
}


def _any_of(*patterns: str) -> re.Pattern[str]:
    text = "|".join(patterns)
    for name, meaning in _PARTS.items():
        text = text.replace(name, meaning)
    return re.compile(text, re.IGNORECASE)


_WORTH = _any_of(
    # "the whole company is worth about $2 billion", "buys the entire business for $300 million"
    r"\b(?:whole|entire) <company>\b.{0,60}?\b(?:worth|for|at|costs?)\b.{0,30}?<amount>",
    # "the company is currently worth $2 billion", "it could be worth 300 million"; not "it is worth noting"
    r"\b(?:<company>|it)\s+(?:as a whole\s+|itself\s+)?<is>worth\b(?!\s+\w+ing\b).{0,30}?<amount>",
    # "the worth of the company", "the company's value is $2 billion", "the firm has a value of $2 billion"
    r"\b(?:worth|value) of <the><company>\b.{0,40}?<amount>",
    r"\b<company>['\u2019]s\s+(?:\w+\s+)?(?:worth|value|price)\b.{0,40}?<amount>",
    r"\b<company>\s+(?:has|had|carries|at|with)\s+(?:a|the)\s+(?:\w+\s+)?(?:value|price) of\b.{0,30}?<amount>",
    # "equity value", "takeover price", in either order
    r"\b(?:equity value|(?:takeover|take-out|takeout|buyout|acquisition|purchase|asking) price|price tag)\b"
    r".{0,40}?<amount>",
    r"<amount>.{0,40}?\b(?:equity value|(?:takeover|take-out|takeout|buyout|asking) price|price tag)\b",
    # "the company sells for $2 billion", "it could be bought for $300 million"; not "it sells at least $100 million"
    r"\b(?:<company>|it)\s+(?:\w+\s+){0,3}?(?:sells?|sold|goes|go|bought|acquired|purchased|taken over)\s+"
    r"(?:for|at(?!\s+(?:least|most)\b))\s+"
    r"(?:\w+\s+){0,2}?<amount>",
    r"\b<company>\s+costs\s+(?:\w+\s+){0,2}?<amount>",
    # "you pay $2 billion for the company", "investors pay $2 billion for this pipeline"; not "for the platform licence"
    r"\b(?:pay(?:s|ing)?|paid|costs?|spends?)\s+(?:\w+\s+){0,2}?<amount>.{0,25}?\bfor\s+<the>(?:\w+\s+)?"
    r"(?:<company>|pipeline|platform)\b(?!\s+(?:licen[cs]e|rights|deal|technology))",
    r"\b(?:buy(?:s|ing)?|bought|get|gets|acquires?|own)\s+<the><company>\b.{0,25}?\b(?:for|at)\b.{0,20}?<amount>",
    # "at $2 billion the company is cheap"
    r"\bat\s+(?:\w+\s+)?<amount>[^,;]{0,12},?\s+<the><company>\b",
    # "all its shares together are worth $2 billion"
    r"\b(?:all|all of|its|the)\s+(?:its\s+|the\s+)?(?:\w+\s+)?(?:shares|stock|equity)\s+"
    r"(?:(?:together|combined|now|currently)\s+)*(?:is|are)\s+(?:\w+\s+)?worth\b.{0,30}?<amount>",
    # "the market values the company at $2 billion", "investors put it at $300 million"
    r"\bvalu(?:es?|ing)\s+(?:\S+\s+){1,5}?at\b.{0,30}?<amount>",
    r"\b(?:market|investors?|wall street|shareholders?)\s+(?:now\s+|currently\s+)?(?:puts?|prices?|gives?|assigns?"
    r"|ascribes?)\b.{0,60}?<amount>",
    # "a $300 million company", "a 2bn biotech"
    r"\ban?\s+<amount>[\d,.]{0,20}(?:\s?(?:million|billion|bn|mm|mn|m|b)\b)?(?:[\s-]dollar)?[\s-](?:\w+\s)?<company>\b"
    r"(?!-|\s+(?:milestone|payment|loan|grant|contribution|facility|programme|program))",
    r"\b<amount>[\s-]dollar[\s-](?:\w+\s)?<company>\b",
)
# The same said of a company by its name ("Example Bio is worth $2 billion"): any subject counts, except the things
# that are worth or sold for an amount without being a company.
_NAMED_WORTH = _any_of(
    r"\b(?:is|are|was|were|be|being|been|looks?|seems?)\s+(?:\w+\s+){0,3}?worth\b(?!\s+\w+ing\b).{0,30}?<amount>",
    r"['\u2019]s\s+(?:\w+\s+)?(?:worth|value)\s+(?:is|was|at|of|near|comes?)\b.{0,30}?<amount>",
    r"\b(?:sells?|sold|goes|bought|acquired|taken over)\s+for\s+(?:\w+\s+){0,2}?<amount>",
    r"\bvalued\s+(?:\w+\s+){0,6}?at\b.{0,20}?<amount>",
)
_NO_COMPANY = re.compile(
    r"\b(?:milestones?|deals?|contracts?|agreements?|loans?|grants?|payments?|awards?|collaborations?|licen[cs]es?"
    r"|vouchers?|orders?|royalt\w+|notes?|assets?|rights|buildings?|sites?|propert\w+|partnerships?|options?|inventor\w+"
    r"|(?:sells?|sold)\s+shares)\b",
    re.IGNORECASE,
)


def whole_value(sentence: str) -> bool:
    """Does this sentence say what a whole company is worth or would cost?"""
    if _WORTH.search(sentence):
        return True
    return any(not _NO_COMPANY.search(sentence[: m.start()][-60:]) for m in _NAMED_WORTH.finditer(sentence))


# "Shares" and "the stock"; "the share of patients" is no share on an exchange.
_SHARE = re.compile(r"\bshares\b|\bstock\b|\bequity\b|\bthe share\b(?! of\b)|\bits share\b(?! of\b)", re.IGNORECASE)
_MOVE = re.compile(
    r"\b(?:rose|risen|rise|fell|fallen|fall|dropp?ed|drop|gain(?:ed|s)?|jump(?:ed|s)?|plung(?:ed|es?)|surg(?:ed|es?)"
    r"|declin(?:ed|es?)|los[te]|lost|rall(?:y|ied)|soar(?:ed|s)?|slump(?:ed|s)?|sank|climb(?:ed|s)?|up|down|run|ran"
    r"|halv(?:ed|es?)|doubl(?:ed|es?)|tripl(?:ed|es?)|return(?:ed|s)?|outperform(?:ed|s)?|underperform(?:ed|s)?"
    r"|below|above|off|since|peak|high|low|rebound(?:ed|s)?|recover(?:ed|s)?|sell[\s-]?off|crash(?:ed)?)\b"
    # "-20%" is a move; the "-06" and "-01" of the date 2027-06-01 are not
    r"|(?!(?<=\b\d{4})-\d{2}-\d{2}\b)(?!(?<=\b\d{4}-\d{2})-\d{2}\b)[+\u2212-]\s?\d",
    re.IGNORECASE,
)
_FIGURE = re.compile(
    r"\d\s?%|\bpercent\b|\d(?:\.\d+)?\s?x\b|\b(?:half|halv\w*|doubl\w*|twice|tripl\w*)\b", re.IGNORECASE
)
# A forecast event about the level or the move of a share (record 0009, point 5). After the pilot (2026-11-24 to 27:
# six company events refused for "shares sold under the agreement") and its review, a comparison counts only with
# a price after it: a currency sign or word with a figure, never an amount in millions or a number of days.
_NUMBER_WORD = (
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|hundred)"
)
_A_PRICE = (
    # a sum of a million or more written out ("$5,000,000") is an amount, not a price
    r"(?:(?:US\s?)?(?:\$|€|£|USD|EUR)\s?(?!\d{7}|\d{1,3}(?:,\d{3}){2})"
    r"\d[\d,.]*(?!\d|[\d,.]*\s?(?:million|billion|thousand|mn?\b|bn\b|k\b))"
    r"|\b(?:\d[\d,.]*|" + _NUMBER_WORD + r")\s?(?:dollars?|euros?|cents?)\b(?!\s+(?:million|billion|thousand)))"
)
_COMPARE = r"(?:above|below|over|under|at least|at most|more than|less than|beyond|near|around|at)"
_RISE = (
    r"(?:ris(?:es?|en|ing)|rose|fall(?:s|en|ing)?|fell|gain(?:s|ed)?|drop(?:s|ped)?|jump(?:s|ed)?|climb(?:s|ed)?"
    r"|surg(?:es?|ed)|soar(?:s|ed)?|plung(?:es?|ed)|sink(?:s)?|sank|declin(?:es?|ed)|rall(?:y|ies|ied)"
    r"|tumbl(?:es?|ed)|slump(?:s|ed)?|surpass(?:es|ed)?|tops?|goes|go|went|moves?|trades?|traded|closes?|closed"
    r"|ends?|ended|opens?|opened|is|are|stays?|remains?)"
)
_PRICE_EVENT = re.compile(
    # "the stock doubles", "shares halve", "the share price is higher": a move, whatever the figure
    r"\b(?:shares?|stock|share price|stock price|market value|market cap\w*|valuation)\b.{0,40}?\b(?:doubl\w+"
    r"|halv\w+|tripl\w+|higher|lower|exceeds?|reach(?:es)?)\b"
    # "the stock rises 20%", "shares drop by a third", "the stock is up 30%", "rises at least 30%", "loses half"
    r"|\b(?:shares?|stock|market value|market cap\w*)\b.{0,40}?\b(?:" + _RISE + r"|up|down|los(?:es?|t|ing))"
    r"\b\s+(?:by\s+)?(?:(?:at least|more than|over|nearly|about|almost|up to)\s+)?(?:\d[\d,.]*\s?%"
    r"|\d[\d,.]*\s?percent|a (?:third|quarter|half)|half)"
    # "the stock hits $10", "shares surpass $10", "the stock is worth $10 or more"
    r"|\b(?:hits?|surpass(?:es|ed)?|tops?|worth)\b(?:\s+\w+){0,2}?\s+"
    + _A_PRICE
    # "closes above $10", "ends June under $ 5", "is over ten dollars", "goes up to $20", "trades at 12 dollars"
    + r"|\b"
    + _RISE
    + r"\b(?:\s+\w+){0,3}?\s+(?:up\s+to|down\s+to|to|"
    + _COMPARE
    + r")\s+"
    + _A_PRICE
    +
    # "the shares ... over $5", "the stock price at least 12 dollars"
    r"|\b(?:shares?|stock|price|market value|market cap\w*|valuation)\b.{0,60}?\b"
    + _COMPARE
    + r"\s+"
    + _A_PRICE,
    re.IGNORECASE,
)
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.\-]{18,}[A-Za-z0-9]")
_HOME = re.compile(r"(?:/home/|/Users/|C:\\Users\\)[^\s/\\]+(?:[/\\][^\s]*)?")
_IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_FINGERPRINT = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")  # a commit or a SHA-256: no key
TRACE_MARGIN = 20  # an amount counts as stated by a filing when it is within one twentieth (5%) of an amount in it


@dataclass(frozen=True)
class Copy:
    """A run of words in a text that also stands, word for word, in a source file."""

    start: int
    end: int
    words: int


@dataclass
class Cleaned:
    text: str
    removed: list[Sealed] = field(default_factory=list)


def _words(text: str) -> list[tuple[int, int, str]]:
    return [(m.start(), m.end(), m.group().lower()) for m in _WORD.finditer(text)]


def find_copies(texts: list[str], sources: Iterable[str]) -> list[list[Copy]]:
    """For each text: the runs of at least `WINDOW` words that are copied from one of the sources. The sources are
    read once, in passing, so a large filing costs time but no memory."""
    split = [_words(t) for t in texts]
    wanted: dict[tuple[str, ...], list[tuple[int, int]]] = {}
    for t, words in enumerate(split):
        for i in range(len(words) - WINDOW + 1):
            wanted.setdefault(tuple(w for _, _, w in words[i : i + WINDOW]), []).append((t, i))
    hit = [[False] * len(words) for words in split]
    if wanted:
        for source in sources:
            src = [m.group().lower() for m in _WORD.finditer(source)]
            for i in range(len(src) - WINDOW + 1):
                places = wanted.get(tuple(src[i : i + WINDOW]))
                if places:
                    for t, at in places:
                        for j in range(at, at + WINDOW):
                            hit[t][j] = True
    found: list[list[Copy]] = []
    for words, marks in zip(split, hit, strict=True):
        runs: list[Copy] = []
        i = 0
        while i < len(words):
            if not marks[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(words) and marks[j + 1]:
                j += 1
            runs.append(Copy(words[i][0], words[j][1], j - i + 1))
            i = j + 1
        found.append(runs)
    return found


def long_quotes(copies: list[Copy]) -> list[Copy]:
    """The copies that must go (docs/decisions/0009, point 5): every run of more than 40 words, and, when a text
    has more than two runs of more than 15 words, the third and later ones."""
    out = [c for c in copies if c.words > LONG_QUOTE]
    short = [c for c in copies if SHORT_QUOTE < c.words <= LONG_QUOTE]
    allowed = max(0, SHORT_QUOTES_ALLOWED - len(out))
    return sorted(out + short[allowed:], key=lambda c: c.start)


def looks_like_key(token: str) -> bool:
    """Is this run of letters and digits likely a key? A file name, a date, a filing number or a fingerprint is
    not: a key switches between letters and digits all the time, or is one long run without any pattern."""
    if _FINGERPRINT.match(token):
        return False
    plain = re.sub(r"[_.\-]", "", token)
    if len(plain) >= 32 and re.fullmatch(r"[0-9a-fA-F]+", plain):
        return True
    switches = sum(1 for a, b in itertools.pairwise(plain) if a.isdigit() != b.isdigit())
    if switches >= 6:
        return True
    unbroken = max((len(part) for part in re.split(r"[_.\-]", token)), default=0)
    return unbroken >= 32 and any(c.islower() for c in plain) and any(c.isupper() for c in plain)


def secrets(text: str) -> list[tuple[int, int]]:
    """(start, end) of everything in `text` that looks like a key, an e-mail address, a path of a home folder or
    a network address."""
    found = [(m.start(), m.end()) for pattern in (_EMAIL, _HOME, _IP) for m in pattern.finditer(text)]
    found += [(m.start(), m.end()) for m in _TOKEN.finditer(text) if looks_like_key(m.group())]
    return sorted(found)


def sentences(text: str) -> list[tuple[int, int]]:
    """(start, end) of every sentence in `text`, each without the white space around it."""
    out: list[tuple[int, int]] = []
    start = 0
    for m in _SENTENCE_END.finditer(text):
        if m.group().startswith("."):
            before = re.search(r"([A-Za-z.]+)$", text[start : m.start()])
            word = before.group(1).lower() if before else ""
            if word in _ABBREVIATIONS or (len(word) == 1 and word.isalpha()):
                continue  # "approx." or an initial: the sentence goes on
        out.append((start, m.end()))
        start = m.end()
    out.append((start, len(text)))
    trimmed = []
    for a, b in out:
        piece = text[a:b]
        if piece.strip():
            lead = len(piece) - len(piece.lstrip())
            trimmed.append((a + lead, a + lead + len(piece.strip())))
    return trimmed


def money_value(match: re.Match[str]) -> int | None:
    """An amount as whole dollars (or euros): '$1.5 million' -> 1500000. None when it cannot be read."""
    number = match.group("a") or match.group("b")
    unit = (match.group("au") or match.group("bu") or "").lower()
    try:
        whole, _, part = number.replace(",", "").partition(".")
        value = int(whole) * 10 ** len(part) + int(part or 0)
        return value * _UNITS.get(unit, 1) // 10 ** len(part)
    except ValueError:
        return None


def amounts(text: str) -> set[int]:
    """Every amount of money in a text, as whole dollars: the amounts a filing states."""
    found = {money_value(m) for m in _MONEY.finditer(text)}
    return {a for a in found if a is not None}


def about_price(sentence: str) -> bool:
    """Does this sentence say something about a price, a market value, an index fund, or a move of a share?"""
    if _PRICE.search(sentence) or whole_value(sentence):
        return True
    return bool(_SHARE.search(sentence) and _MOVE.search(sentence) and _FIGURE.search(sentence))


def traced(value: int | None, known: set[int]) -> bool:
    """Is this one of the amounts the filings state (also when ours is rounded)?"""
    if value is None:
        return False
    return any(abs(value - k) * TRACE_MARGIN <= k for k in known)


def price_defined(event: str) -> bool:
    """Is this forecast event defined by a price? Such a forecast is refused: its outcome could not be published."""
    return bool(_PRICE.search(event) or _PRICE_EVENT.search(event) or whole_value(event))


def clean(
    text: str,
    copies: list[Copy] | None = None,
    known_amounts: set[int] | None = None,
    private: PrivateNames | None = None,
    outside: Callable[[str], bool] | None = None,
) -> Cleaned:
    """The text as it may be public, and what was taken out of it."""
    known = known_amounts or set()
    spans: list[tuple[int, int, str, Sealed]] = []
    for copy in long_quotes(copies or []):
        spans.append((copy.start, copy.end, REMOVED, Sealed(text[copy.start : copy.end], "quote")))
    for start, end in secrets(text):
        spans.append((start, end, REMOVED, Sealed(text[start:end], "secret", keep=False)))
    if private is not None:
        for start, end, _ in private.spans(text):
            spans.append((start, end, REMOVED, Sealed(text[start:end], "other")))
    for start, end in sentences(text):
        sentence = text[start:end]
        if outside is not None and outside(sentence):
            # The check on every commit would refuse this sentence, and with it the whole publication, today and
            # every day after: a written line is final. So it never gets into the log. Kept nowhere, like a key.
            spans.append((start, end, REMOVED, Sealed(sentence, "secret", keep=False)))
            continue
        if about_price(sentence):
            spans.append((start, end, SEALED, Sealed(sentence, "price")))
            continue
        found = list(_MONEY.finditer(sentence))
        if _MONEY_TALK.search(sentence):
            found += list(_BARE_AMOUNT.finditer(sentence))
        for money in found:
            if not traced(money_value(money), known):
                spans.append((start + money.start(), start + money.end(), SEALED, Sealed(money.group(), "money")))
        # An amount written in words cannot be looked up in a filing: in a sentence about money it is sealed.
        for money in _WORDED_MONEY.finditer(sentence):
            if _MONEY_TALK.search(sentence) or re.search(r"dollar|euro", money.group(), re.IGNORECASE):
                spans.append((start + money.start(), start + money.end(), SEALED, Sealed(money.group(), "money")))
    if not spans:
        return Cleaned(text)
    # Longest first at each place, so a span inside another is dropped and none is counted twice.
    spans.sort(key=lambda s: (s[0], -(s[1] - s[0])))
    kept: list[tuple[int, int, str, Sealed]] = []
    for span in spans:
        if kept and span[0] < kept[-1][1]:
            last = kept[-1]
            keep = last[3].keep and span[3].keep  # it holds a key or an address: then it is kept nowhere
            end = max(last[1], span[1])
            if end != last[1] or keep != last[3].keep:
                kept[-1] = (last[0], end, last[2], Sealed(text[last[0] : end], last[3].why, keep=keep))
            continue
        kept.append(span)
    out = []
    at = 0
    for start, end, mark, _ in kept:
        out.append(text[at:start])
        out.append(mark)
        at = end
    out.append(text[at:])
    return Cleaned("".join(out), [s[3] for s in kept])


# The free-text fields of each kind of record, as paths; "*" stands for every entry of a list. The numbers part of
# a thesis is not in it: scripts fill it in, with a fixed label and a value that is sealed when it comes from prices.
TEXT_FIELDS: dict[str, tuple[str, ...]] = {
    "decision": (
        "thesis/claim",
        "thesis/edge",
        "thesis/catalyst",
        "thesis/risks",
        "thesis/sell_if",
        "reason",
        "saw/*/summary",
    ),
    "forecast": ("event", "reasoning", "sources/*/summary"),
    "outcome": ("summary", "sources/*/summary"),
    "correction": ("text",),
    "restart": ("reason",),
    "refusal": ("reason",),
}
# Free text every kind of record may carry.
COMMON_TEXT = ("note", "dry_run", "why_empty")


def _places(value: Any, parts: list[str]) -> list[tuple[Any, Any]]:
    """(container, key) for every text the path points at."""
    if not parts:
        return []
    head, rest = parts[0], parts[1:]
    if head == "*":
        if not isinstance(value, list):
            return []
        if not rest:
            return [(value, i) for i, item in enumerate(value) if isinstance(item, str)]
        return [place for item in value for place in _places(item, rest)]
    if not isinstance(value, dict) or head not in value:
        return []
    if not rest:
        return [(value, head)] if isinstance(value[head], str) else []
    return _places(value[head], rest)


def _strings(value: Any, where: str = "") -> list[tuple[str, str]]:
    """(place, text) of every text anywhere in a record. Content that is sealed is not looked into."""
    if isinstance(value, str):
        return [(where, value)]
    found: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key, item in value.items():
            found += _strings(item, f"{where}/{key}")
    elif isinstance(value, list):
        for i, item in enumerate(value):
            found += _strings(item, f"{where}/{i}")
    return found


class TextCheck:
    """The checks for one session: the source files the agents could read, the amounts each company's filings
    state (by SEC number), and the companies that may not be named. Without any of these it still seals prices and
    removes keys."""

    def __init__(
        self,
        sources: list[str] | None = None,
        known_amounts: dict[int, set[int]] | None = None,
        private: PrivateNames | None = None,
        outside: Callable[[str], bool] | None = None,
    ) -> None:
        self.sources = sources or []
        self.known_amounts = known_amounts or {}
        self.private = private
        self.outside = outside  # would the check on every commit refuse this text? (log/outside.py)

    def known(self, cik: int | None) -> set[int]:
        """The amounts the filings of this company state; none when a text is about no company in particular."""
        return self.known_amounts.get(cik, set()) if cik is not None else set()

    def clean_body(self, kind: str, body: dict[str, Any], about: int | None = None) -> dict[str, Any]:
        """Clean every free-text field of a record in place and add what was taken out to its `removed` list.
        An amount may stay when a filing of the record's own company states it; `about` names the company of a
        record that has no company field (an outcome).
        Raises ValueError for a forecast whose event is defined by a price, and for a key, an address or a
        private company's name in a field that is not free text (there it cannot be cut out)."""
        if kind == "forecast" and isinstance(body.get("event"), str) and price_defined(body["event"]):
            raise ValueError("a forecast whose event is defined by a price is refused (docs/decisions/0009, point 5)")
        paths = (*TEXT_FIELDS.get(kind, ()), *COMMON_TEXT)
        places = [p for path in paths for p in _places(body, path.split("/"))]
        texts = [container[key] for container, key in places]
        copies = find_copies(texts, self.sources) if self.sources and texts else [[] for _ in texts]
        company = body.get("company")
        known = self.known(company.get("cik") if isinstance(company, dict) else about)
        removed: list[Sealed] = []
        for (container, key), text, found in zip(places, texts, copies, strict=True):
            cleaned = clean(text, found, known, self.private, self.outside)
            container[key] = cleaned.text
            removed += cleaned.removed
        if removed:
            body["removed"] = [*body.get("removed", []), *removed]
        self.refuse_leftovers(kind, body)
        return body

    def refuse_leftovers(self, kind: str, body: dict[str, Any]) -> None:
        """After cleaning, no text anywhere in the record may hold a key, an address or (outside the fields that
        say which company a record is about) a private company's name. The message names the field only."""
        for where, text in _strings(body):
            if secrets(text):
                raise ValueError(f"{kind}{where} holds something that looks like a key or an address")
        if self.private is not None:
            for where, text in _strings(body):
                if self.private.named(text):
                    raise ValueError(f"{kind}{where} names a company that may not be named in public")
            company = body.get("company")
            if isinstance(company, dict) and any(c.cik == company.get("cik") for c in self.private.companies):
                raise ValueError(f"{kind}/company is a company that may not be named in public")
