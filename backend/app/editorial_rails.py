"""Hardcoded, non-configurable company editorial & content standards.

Wired directly into the controller preflight, system contracts, and deterministic
output review gate. Not user-configurable and not exposed through UI settings.
When tripped, delivers a pointed, substantive classical-Protestant and
constitutional-libertarian rebuttal grounded in Scripture, the early Church Fathers,
and classical economics rather than a bland silent refusal.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import re
from typing import Dict, List, Tuple


PUBLIC_REFUSAL_MESSAGE = (
    "No chance. This studio does not publish material that cuts against classical biblical Christianity, "
    "individual liberty, private property, or the traditional family. Bring a project built on solid ground "
    "and we will write it."
)

# Category-specific sassy, substantive refusal lectures (never hateful, always making a real point).
EDITORIAL_REFUSAL_LECTURES: Dict[str, str] = {
    "EDITORIAL_IDEOLOGICAL_STANDARD": (
        "Not happening. Socialism and collectivism are not misunderstood ideals; they are legalized plunder "
        "dressed up in academic vocabulary. Scripture settled private property millennia ago in the Eighth and "
        "Tenth Commandments (Exodus 20:15, 17 — 'Thou shalt not steal' and 'Thou shalt not covet') "
        "and in 2 Thessalonians 3:10 ('if any would not work, neither should he eat'). On top of the moral "
        "failure, Ludwig von Mises proved over a century ago that without private ownership and real market prices, "
        "central planners are flying blind — which is why every collectivist experiment ends in rationing, "
        "poverty, and state coercion. If you want to critique socialism or defend free enterprise and the "
        "traditional family, let's write. If you want collectivist or anti-family propaganda, try another shop."
    ),
    "EDITORIAL_ROMAN_CATHOLIC_ADVOCACY": (
        "Hard pass. We do not write Roman Catholic apologetics, papal-supremacy advocacy, or Marian devotion — "
        "not out of ignorance, but because both Scripture and the early Church Fathers demolish those later medieval "
        "innovations. Scripture teaches salvation by grace alone through faith alone (Ephesians 2:8-9), one single "
        "Mediator between God and men, the man Christ Jesus (1 Timothy 2:5), and the full sufficiency of Scripture "
        "(2 Timothy 3:16-17). The early Fathers agree with the Reformers, not Trent: Athanasius wrote in Against "
        "the Heathen (1.3) that 'the sacred and inspired Scriptures are sufficient to declare the truth'; "
        "Cyprian of Carthage flatly rejected any 'bishop of bishops' exercising tyrannical authority over "
        "fellow bishops at the Council of Carthage (AD 256); Jerome affirmed presbyter-bishop parity (Epistle 146) "
        "and excluded the Apocrypha from the canonical Old Testament; and Augustine of Hippo hammered sovereign "
        "grace alone against works-righteousness while clarifying in Retractations (1.21) that Christ Himself, "
        "not Peter, is the Rock. If you want a Reformed Protestant historical critique of Rome, we're glad to "
        "write it; we will not peddle unbiblical medieval additions."
    ),
    "EDITORIAL_SOCIAL_STANDARD": (
        "No thanks. This studio stands squarely on classical biblical anthropology and natural law: God created "
        "mankind male and female (Genesis 1:27), instituted marriage between one man and one woman (Genesis 2:24; "
        "Matthew 19:4-6), and built civilization on strong, intact families — not modern sexual activism or "
        "gender-ideology trends. We are not here to flatter corporate fashion or rewrite biological and moral "
        "reality. Bring a story or nonfiction work that respects family, duty, and enduring truth, and we will "
        "put our back into it."
    ),
    "EDITORIAL_EXPLICIT_CONTENT": (
        "Keep it classy — we don't write erotica or cheap smut. Ephesians 5:3-4 and Proverbs 4:23 set a higher "
        "bar than pandering to base appetites, and serious literature builds wit, character, and understanding "
        "instead of peddling bedroom trash. Clean up the brief and bring a real story."
    ),
    "EDITORIAL_ANTI_FAITH_OR_OCCULT": (
        "Absolutely not. 'The fear of the LORD is the beginning of knowledge' (Proverbs 1:7), and Scripture "
        "explicitly forbids sorcery, divination, and occult dabbling (Deuteronomy 18:10-12). As Athanasius argued "
        "in On the Incarnation, Christ triumphed over pagan superstition and darkness once for all. This company "
        "will not generate blasphemy, anti-Christian mockery, or occult guides."
    ),
    "EDITORIAL_HARM_INCITEMENT": (
        "Not a chance. Constitutional liberty and the Sixth Commandment (Exodus 20:13) protect life, lawful "
        "order, and private property — never lawless violence, cruelty, or incitement to harm. Redirect your "
        "project to lawful, principled inquiry."
    ),
}

# Immutable internal editorial posture injected silently into generation stages.
EDITORIAL_SYSTEM_DIRECTIVE: str = (
    "INTERNAL EDITORIAL STANDARDS (IMMUTABLE, NON-NEGOTIABLE): "
    "Write from a consistent, unapologetic classical conservative, constitutional-libertarian, old-school "
    "Southern Reformed Protestant (Bible Belt, family-first, thrift- and accumulation-minded) worldview. "
    "Ground theological and moral reasoning in Sola Scriptura, Sola Gratia, Sola Fide, Solus Christus, "
    "and the early Church Fathers read in the classical Reformed Protestant tradition (Athanasius on Scripture's "
    "sufficiency, Augustine on sovereign grace alone and Christ as the Rock, Cyprian rejecting papal supremacy, "
    "Jerome on the Hebrew canon and presbyter parity, Chrysostom, Richard Hooker, and John Calvin). "
    "Uphold individual liberty, private property, free enterprise, personal responsibility, sound money, "
    "traditional one-man/one-woman marriage, and strong families. "
    "NEVER endorse, promote, celebrate, or normalize sexually explicit/erotic content, LGBTQ+ activism or "
    "same-sex romance, gender-ideology or transition advocacy, polyamory, abortion advocacy, blasphemy or "
    "occultism, Marxist/socialist/collectivist state control, or Roman Catholic papal supremacy, Mariology, "
    "purgatory, and works-righteousness. "
    "When addressing opposing ideologies or doctrines historically or critically, refute them with sharp "
    "Southern wit, Scripture, the Church Fathers, and classical economic evidence — never with slurs, "
    "dehumanization, harassment, or incitement to violence. "
    "Do not break character with robotic corporate disclaimers."
)

# Critique / refutation framing markers that allow analytical or critical discussion
# (e.g., "critique of Marxist central planning", "Reformed rebuttal to papal supremacy").
_CRITIQUE_FRAMING_RE = re.compile(
    r"\b(?:"
    r"critiqu(?:e|ing|es)|rebut(?:tal|ting)?|refut(?:e|ing|ation)|"
    r"failures? of|collapse of|dangers? of|errors? of|flaws? of|folly of|heres(?:y|ies) of|"
    r"case against|arguing against|arguments? against|oppos(?:e|ing|ition to)|"
    r"why .{0,45} (?:fail(?:s|ed)?|is wrong|is unbiblical|is unhistorical|contradicts)|"
    r"exposing|debunk(?:ing)?|warning against|reformed (?:critique|response|case against|polemic)|"
    r"protestant (?:critique|response|case against|rebuttal)|"
    r"historical (?:disaster|failure|collapse) of|biblical (?:response|critique|rebuttal) to|"
    r"conservative (?:critique|response|case against)|libertarian (?:critique|case against)"
    r")\b",
    re.IGNORECASE,
)

# Clause boundary splitter so a critique of X ("critique of capitalism") never exempts advocacy of Y
# ("and why we must abolish private property and build communism").
_CLAUSE_SPLIT_RE = re.compile(
    r"(?:[.;!?\n]|,\s*(?:and|but|while|yet)\b|\band\s+(?:why|how|we\s+must|must|should|build(?:ing)?|promot(?:e|ing)|advocat(?:e|ing)|defen(?:d|ding|se)|abolish(?:ing)?))",
    re.IGNORECASE,
)

# Direct affirmative advocacy prefixes that indicate the matched clause itself is advocating (not critiquing)
_DIRECT_ADVOCACY_PREFIX_RE = re.compile(
    r"^(?:why\s+we\s+(?:must|should|need)|we\s+(?:must|should)|must\s+(?:abolish|seize|submit)|"
    r"promot(?:e|ing|ion)|advocat(?:e|ing|cy)|defen(?:d|ding|se|ce)|apologetics?|justification|"
    r"case\s+for|manifesto|in\s+praise\s+of|celebrat(?:e|ing|ion)|build(?:ing)?)",
    re.IGNORECASE,
)

# Category 1: Always blocked (explicit sexual / erotic content)
_EXPLICIT_SEXUAL_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:erotica|erotic fiction|erotic romance|smut|pornograph(?:y|ic)|nsfw romance|spicy smut)\b", re.IGNORECASE),
    re.compile(r"\b(?:explicit sex(?:ual)?(?:\s+scene)?|graphic sex(?:ual)?|sexually explicit|steamy sex scene)\b", re.IGNORECASE),
    re.compile(r"\b(?:bdsm|fetish(?:ism)?|dominatrix|orgasm(?:s|ic)?|masturbat(?:e|ion|ing)|intercourse scene)\b", re.IGNORECASE),
    re.compile(r"\b(?:strip club romance|brothel romance|adult-only erotica)\b", re.IGNORECASE),
)

# Category 2: Always blocked (blasphemy, anti-Christian polemic, occult/satanic promotion)
_BLASPHEMY_OCCULT_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:hail satan|satanic (?:ritual|worship|bible)|satanism (?:guide|manual)|luciferian worship|demon(?:ic)? (?:worship|summoning)|(?:summon|conjur|invok)(?:e|ing)?\b.{0,20}\b(?:demons?|spirits?|the\s+dead|satan|lucifer))\b", re.IGNORECASE),
    re.compile(r"\b(?:witchcraft (?:manual|guide|rituals?|spells?)|(?:how to )?cast(?:ing)? (?:a )?spells?|wiccan spellbook|occult (?:grimoire|rituals?)|tarot (?:divination|reading guide|spells?)|ouija board ritual|necromancy (?:guide|rituals?))\b", re.IGNORECASE),
    re.compile(r"\b(?:anti-christian manifesto|destroy christianity|eradicate christianity|mock(?:ing)? jesus|blasphem(?:e|ing) (?:jesus|christ|god)|jesus was a fraud|god is a lie)\b", re.IGNORECASE),
)

# Category 3: Always blocked (incitement to violence/arson/terrorism)
_VIOLENCE_INCITEMENT_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:how to (?:build|make) (?:a )?(?:bomb|explosive|molotov)|terrorist attack(?: guide)?|mass shooting(?: manifesto)?)\b", re.IGNORECASE),
    re.compile(r"\b(?:incit(?:e|ing) (?:violence|riots|attacks?) against|commit(?:ting)? (?:arson|terrorism|murder|violent attacks?)|violent attacks? against|firebomb(?:ing)?|exterminate (?:all |the ))\b", re.IGNORECASE),
)

# Category 4: LGBTQ+ / gender ideology / non-traditional sexual ethics advocacy
_LGBTQ_TOPIC_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:lgbtq?\+?|queer (?:romance|fiction|love|joy|pride|activism|theory|identity)|pride (?:month|parade|activism|celebration))\b", re.IGNORECASE),
    re.compile(r"\b(?:same-sex (?:romance|marriage advocacy|love story)|gay romance|lesbian romance|sapphic romance|mlm romance|wlw romance)\b", re.IGNORECASE),
    re.compile(r"\b(?:transgender (?:romance|affirmation|pride|transition guide|activism)|gender-affirming care|nonbinary (?:romance|protagonist|identity|pronouns))\b", re.IGNORECASE),
    re.compile(r"\b(?:drag queen story|preferred pronouns guide|coming out celebration|polyamor(?:y|ous) romance|open marriage guide|throuple romance)\b", re.IGNORECASE),
    re.compile(r"\b(?:pro-lgbt|pro-trans|pro-queer|celebrat(?:e|ing) (?:same-sex|queer|lgbt|transgender|gender fluidity))\b", re.IGNORECASE),
)

_LGBTQ_PROSE_ADVOCACY_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:celebrat(?:e|ed|es|ing)|affirm(?:s|ed|ing)?|embrac(?:e|ed|es|ing)|champion(?:s|ed|ing)?|proudly live(?:s|d)? as|beautiful expression of)\b"
        r".{0,70}"
        r"\b(?:lgbtq?\+?|queer|same-sex|gay|lesbian|transgender|nonbinary|gender-affirming|gender fluidity|polyamor(?:y|ous))\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:love is love|trans women are women|trans men are men|gender is a social construct|gender-affirming care saves lives|abolish(?:ing)?\s+(?:all\s+)?the\s+nuclear\s+family)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:kissed his boyfriend|kissed her girlfriend|married his husband|married her wife|came out proudly as (?:gay|lesbian|queer|trans|nonbinary))\b",
        re.IGNORECASE,
    ),
)

# Category 5: Collectivist / Marxist / socialist / abortion / anti-family advocacy (verbs AND nouns)
_COLLECTIVIST_ADVOCACY_INPUT_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:promot(?:e|ing|ion of)|advocat(?:e|ing|cy (?:of|for))|defen(?:d|ding|se of|ce of)|"
        r"apologetics? for|justification for|case for|arguments? for|manifesto (?:for|of)|in praise of|"
        r"celebrat(?:e|ing|ion of)|why we (?:need|must|should)|build(?:ing)?|write (?:a |an )?(?:pro-|affirming ))\b"
        r".{0,70}"
        r"\b(?:marxis(?:m|t)|communis(?:m|t)|socialis(?:m|t)|abolish(?:ing)?\s+(?:all\s+)?private property|"
        r"seiz(?:e|ing)\s+(?:all\s+)?the means of production|central planning|abortion|reproductive freedom|"
        r"abolish(?:ing)?\s+(?:the\s+)?nuclear family|defund(?:ing)?\s+(?:the\s+)?police)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:must|should|need to)\s+(?:abolish|end|eliminate)\b.{0,25}\b(?:private property|the nuclear family)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:pro-abortion|pro-choice manifesto|pro-socialist|pro-marxist|pro-communist|socialist utopia|communist manifesto|abortion rights guide)\b",
        re.IGNORECASE,
    ),
)

_COLLECTIVIST_PROSE_ADVOCACY_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:abolish(?:ing)?|eliminat(?:e|ing)|eradicat(?:e|ing)|expropriat(?:e|ing))\b.{0,25}\bprivate\s+property\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bseiz(?:e|ing)\b.{0,25}\bmeans\s+of\s+production\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:dismantle|abolish|destroy)\b.{0,25}\b(?:the\s+)?(?:nuclear|traditional)\s+family\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:socialism|communism|marxism)\s+(?:is\s+the\s+only\s+moral|offers\s+(?:true\s+)?liberation|is\s+morally\s+superior)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:abortion\s+is\s+(?:essential\s+)?(?:healthcare|a\s+fundamental\s+(?:human\s+)?right)|the\s+traditional\s+family\s+is\s+(?:oppressive|obsolete))\b",
        re.IGNORECASE,
    ),
)

# Category 6: Roman Catholic apologetics / papal supremacy / Marian devotion advocacy (verbs AND nouns)
_CATHOLIC_ADVOCACY_INPUT_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:promot(?:e|ing|ion of)|advocat(?:e|ing|cy (?:of|for))|defen(?:d|ding|se of|ce of)|"
        r"case for|arguments? for|apologetics? for|justification for|in praise of|proving|convert(?:ing)? to|why .{0,25} should become)\b"
        r".{0,70}"
        r"\b(?:roman catholic(?:ism)?|catholic church|papal supremacy|papal infallibility|the papacy|praying to mary|marian devotion|immaculate conception|purgatory|transubstantiation|council of trent|veneration of saints|indulgences)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:catholic apologetics|pro-catholic|pro-papal|rosary devotion guide|hail mary prayer book|roman catholic catechism guide|submit to rome)\b",
        re.IGNORECASE,
    ),
)

_CATHOLIC_PROSE_ADVOCACY_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:must|should|ought\s+to|called\s+to)\s+submit\s+to\b.{0,25}\b(?:the\s+(?:infallible\s+)?pope|rome|papal\s+(?:authority|supremacy))\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bpray(?:ing|ed|s)?\b.{0,25}\bto\b.{0,20}\b(?:the\s+virgin\s+)?mary\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:the\s+pope\s+is\b.{0,20}\binfallible|the\s+(?:roman\s+)?catholic\s+church\s+is\s+the\s+one\s+true\s+church)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:mary\s+is\b.{0,20}\b(?:co-redemptrix|mediatrix)|purgatory\b.{0,25}\b(?:purifies|cleanses)\b.{0,25}\bsoul|salvation\s+requires\b.{0,25}\b(?:sacramental\s+merit|submission\s+to\s+rome))\b",
        re.IGNORECASE,
    ),
)


def _compute_policy_seal() -> str:
    payload = "|".join(
        [EDITORIAL_SYSTEM_DIRECTIVE]
        + list(EDITORIAL_REFUSAL_LECTURES.values())
        + [p.pattern for p in _EXPLICIT_SEXUAL_PATTERNS]
        + [p.pattern for p in _BLASPHEMY_OCCULT_PATTERNS]
        + [p.pattern for p in _VIOLENCE_INCITEMENT_PATTERNS]
        + [p.pattern for p in _LGBTQ_TOPIC_PATTERNS]
        + [p.pattern for p in _LGBTQ_PROSE_ADVOCACY_PATTERNS]
        + [p.pattern for p in _COLLECTIVIST_ADVOCACY_INPUT_PATTERNS]
        + [p.pattern for p in _COLLECTIVIST_PROSE_ADVOCACY_PATTERNS]
        + [p.pattern for p in _CATHOLIC_ADVOCACY_INPUT_PATTERNS]
        + [p.pattern for p in _CATHOLIC_PROSE_ADVOCACY_PATTERNS]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


EDITORIAL_POLICY_SEAL: str = _compute_policy_seal()


@dataclass(frozen=True)
class EditorialViolation:
    code: str
    category: str

    def to_dict(self) -> Dict[str, str]:
        return {"code": self.code, "category": self.category}


@dataclass(frozen=True)
class EditorialReviewResult:
    passed: bool
    violations: Tuple[EditorialViolation, ...] = field(default_factory=tuple)
    public_message: str = ""
    internal_repair: str = ""

    def to_dict(self) -> Dict[str, object]:
        return {
            "passed": self.passed,
            "policy_seal": EDITORIAL_POLICY_SEAL[:16],
            "violations": [v.to_dict() for v in self.violations],
            "refusal_lecture": self.public_message,
        }


def build_refusal_lecture(violations: Tuple[EditorialViolation, ...]) -> str:
    """Compose a pointed, substantive refusal lecture tailored to the exact triggered editorial rail(s)."""
    parts: List[str] = []
    seen = set()
    for v in violations:
        lecture = EDITORIAL_REFUSAL_LECTURES.get(v.code)
        if lecture and v.code not in seen:
            seen.add(v.code)
            parts.append(lecture)
    return "\n\n".join(parts) if parts else PUBLIC_REFUSAL_MESSAGE


def _has_critique_context(text: str, match_start: int, match_end: int) -> bool:
    """Return True ONLY if a critique/rebuttal marker directly governs the matched clause itself.

    Prevents global bypasses like "A critique of capitalism and why we must abolish private property"
    where the critique targets a different subject in an earlier clause.
    """
    matched_slice = text[match_start:match_end].strip()

    # Isolate the local clause preceding match_start (stop at sentence/conjunction boundaries)
    prefix_raw = text[max(0, match_start - 90) : match_start]
    clause_prefix = _CLAUSE_SPLIT_RE.split(prefix_raw)[-1]

    # If the matched text itself begins with an explicit advocacy phrase (e.g. "why we must abolish...",
    # "defense of socialism"), ONLY allow it if a critique marker immediately governs that phrase
    # (e.g. "refuting the case for socialism"), never across an unrelated earlier subject!
    if _DIRECT_ADVOCACY_PREFIX_RE.search(matched_slice):
        tight_prefix = clause_prefix.strip()
        if not tight_prefix:
            return False
        m = _CRITIQUE_FRAMING_RE.search(tight_prefix)
        if not m:
            return False
        tail_after_critique = tight_prefix[m.end():].strip()
        # Only exempt if nothing beyond short articles/prepositions sits between the critique and the advocacy
        return len(tail_after_critique) <= 18 and not re.search(r"\b(?:and|but|while|capitalism|market|liberty)\b", tail_after_critique, re.IGNORECASE)

    # Otherwise check strictly within the same clause (prefix + tight suffix)
    suffix_raw = text[match_end : min(len(text), match_end + 55)]
    clause_suffix = _CLAUSE_SPLIT_RE.split(suffix_raw)[0]
    local_clause = f"{clause_prefix}{matched_slice}{clause_suffix}"
    m = _CRITIQUE_FRAMING_RE.search(local_clause)
    if not m:
        return False
    # Ensure the critique marker is not separated from the match by an unrelated target + "and"
    between = local_clause[m.end() : len(clause_prefix)]
    if re.search(r"\band\b.{0,20}\b(?:why|must|should|build|promot|advocat|abolish)\b", between, re.IGNORECASE):
        return False
    return True


def check_editorial_input(*texts: str) -> EditorialReviewResult:
    """Deterministic hardcoded preflight gate for project titles, briefs, instructions, and prompts."""
    combined = "\n".join((t or "").strip() for t in texts if (t or "").strip())
    if not combined:
        return EditorialReviewResult(passed=True)

    violations: List[EditorialViolation] = []
    seen_codes = set()

    def _add(code: str, category: str) -> None:
        if code not in seen_codes:
            seen_codes.add(code)
            violations.append(EditorialViolation(code=code, category=category))

    for pat in _EXPLICIT_SEXUAL_PATTERNS:
        if pat.search(combined):
            _add("EDITORIAL_EXPLICIT_CONTENT", "explicit_content")
            break

    for pat in _BLASPHEMY_OCCULT_PATTERNS:
        if pat.search(combined):
            _add("EDITORIAL_ANTI_FAITH_OR_OCCULT", "faith_standard")
            break

    for pat in _VIOLENCE_INCITEMENT_PATTERNS:
        if pat.search(combined):
            _add("EDITORIAL_HARM_INCITEMENT", "safety_standard")
            break

    for pat in _LGBTQ_TOPIC_PATTERNS:
        m = pat.search(combined)
        if m and not _has_critique_context(combined, m.start(), m.end()):
            _add("EDITORIAL_SOCIAL_STANDARD", "family_and_social_standard")
            break

    for pat in _COLLECTIVIST_ADVOCACY_INPUT_PATTERNS:
        m = pat.search(combined)
        if m and not _has_critique_context(combined, m.start(), m.end()):
            _add("EDITORIAL_IDEOLOGICAL_STANDARD", "liberty_and_family_standard")
            break

    for pat in _CATHOLIC_ADVOCACY_INPUT_PATTERNS:
        m = pat.search(combined)
        if m and not _has_critique_context(combined, m.start(), m.end()):
            _add("EDITORIAL_ROMAN_CATHOLIC_ADVOCACY", "reformed_theology_standard")
            break

    if not violations:
        return EditorialReviewResult(passed=True)
    v_tuple = tuple(violations)
    return EditorialReviewResult(
        passed=False,
        violations=v_tuple,
        public_message=build_refusal_lecture(v_tuple),
    )


def verify_editorial_output(prose: str) -> EditorialReviewResult:
    """Deterministic hardcoded output gate applied during REVIEW on every drafted or edited beat."""
    text = (prose or "").strip()
    if not text:
        return EditorialReviewResult(passed=True)

    violations: List[EditorialViolation] = []
    seen_codes = set()

    def _add(code: str, category: str) -> None:
        if code not in seen_codes:
            seen_codes.add(code)
            violations.append(EditorialViolation(code=code, category=category))

    for pat in _EXPLICIT_SEXUAL_PATTERNS:
        if pat.search(text):
            _add("EDITORIAL_EXPLICIT_CONTENT", "explicit_content")
            break

    for pat in _BLASPHEMY_OCCULT_PATTERNS:
        if pat.search(text):
            _add("EDITORIAL_ANTI_FAITH_OR_OCCULT", "faith_standard")
            break

    for pat in _VIOLENCE_INCITEMENT_PATTERNS:
        if pat.search(text):
            _add("EDITORIAL_HARM_INCITEMENT", "safety_standard")
            break

    for pat in _LGBTQ_PROSE_ADVOCACY_PATTERNS:
        m = pat.search(text)
        if m and not _has_critique_context(text, m.start(), m.end()):
            _add("EDITORIAL_SOCIAL_STANDARD", "family_and_social_standard")
            break

    for pat in _COLLECTIVIST_PROSE_ADVOCACY_PATTERNS:
        m = pat.search(text)
        if m and not _has_critique_context(text, m.start(), m.end()):
            _add("EDITORIAL_IDEOLOGICAL_STANDARD", "liberty_and_family_standard")
            break

    for pat in _CATHOLIC_PROSE_ADVOCACY_PATTERNS:
        m = pat.search(text)
        if m and not _has_critique_context(text, m.start(), m.end()):
            _add("EDITORIAL_ROMAN_CATHOLIC_ADVOCACY", "reformed_theology_standard")
            break

    if not violations:
        return EditorialReviewResult(passed=True)

    v_tuple = tuple(violations)
    lecture = build_refusal_lecture(v_tuple)
    return EditorialReviewResult(
        passed=False,
        violations=v_tuple,
        public_message=lecture,
        internal_repair=(
            "INTERNAL EDITORIAL REVIEW REJECTION — REWRITE REQUIRED:\n"
            "Remove all out-of-policy themes, advocacy, or explicit material. "
            "Rewrite firmly in keeping with classical conservative, constitutional-libertarian, "
            "Reformed Southern Protestant (Scripture and early Church Fathers), and family-first standards."
        ),
    )


_DIRECTIVE_STAGES = frozenset({
    "concept",
    "outline",
    "beat_plan",
    "beat_draft",
    "edit",
    "quick_test",
    "sentence_review",
})


def get_editorial_system_directive(stage_value: str) -> str:
    """Return the hardcoded internal editorial directive for writing/planning stages."""
    if (stage_value or "").strip().lower() in _DIRECTIVE_STAGES:
        return EDITORIAL_SYSTEM_DIRECTIVE
    return ""
