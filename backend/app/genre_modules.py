"""Locked Fiction & Nonfiction Writing Modules for Tomey General Company — Qwen Book Studio.

Free-text genre typing is intentionally disabled so the Qwen controller always operates under
an explicit, validated constraint profile (register, anti-drift guardrails, ledger priorities,
beat sizing defaults, and Anti-LLM Style Gate filter overrides).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

BOOK_CATEGORIES: Tuple[str, ...] = ("fiction", "nonfiction")


@dataclass(frozen=True)
class GenreModule:
    id: str
    category: str  # "fiction" | "nonfiction"
    label: str
    description: str
    default_target_beats: int
    default_min_words: int
    default_target_words: int
    is_narrative_default: bool
    ban_narrative_bullets: bool
    ban_discipline_signposting: bool
    register_directive: str
    anti_drift_rules: str
    ledger_priority: Tuple[str, ...]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "category": self.category,
            "label": self.label,
            "description": self.description,
            "default_target_beats": self.default_target_beats,
            "default_min_words": self.default_min_words,
            "default_target_words": self.default_target_words,
            "is_narrative_default": self.is_narrative_default,
            "ban_narrative_bullets": self.ban_narrative_bullets,
            "ban_discipline_signposting": self.ban_discipline_signposting,
            "register_directive": self.register_directive,
            "anti_drift_rules": self.anti_drift_rules,
            "ledger_priority": list(self.ledger_priority),
        }


GENRE_MODULES: Tuple[GenreModule, ...] = (
    # ==================================================================
    # FICTION MODULES (16 — full spectrum from literary to children's)
    # ==================================================================
    GenreModule(
        id="literary_fiction",
        category="fiction",
        label="Literary Fiction",
        description="Character-driven prose focused on interiority, subtext, sensory precision, and moral complexity.",
        default_target_beats=180,
        default_min_words=750,
        default_target_words=880,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Write grounded, scene-level literary prose anchored in concrete sensory observation, "
            "psychological subtext, and natural human speech. Show tension through physical action, "
            "restraint, and silence rather than explaining themes aloud."
        ),
        anti_drift_rules=(
            "NEVER lecture like a textbook, essay, or policy memo. NEVER summarize character emotions "
            "clinically or moralize at the end of a beat. Zero sing-song rhyme or fairytale whimsy."
        ),
        ledger_priority=("character", "timeline", "definition", "terminology"),
    ),
    GenreModule(
        id="historical_fiction",
        category="fiction",
        label="Historical Fiction",
        description="Period-authentic narrative grounded in historical material culture, trade, politics, and speech.",
        default_target_beats=190,
        default_min_words=750,
        default_target_words=900,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Immerse the scene in period-accurate tools, weather, labor, social hierarchies, and vernacular "
            "without anachronistic modern slang or therapy-speak. Anchor historical events through lived witness."
        ),
        anti_drift_rules=(
            "NEVER insert modern 21st-century idioms, corporate jargon, or Wikipedia-style historical lectures. "
            "Keep historical facts embedded in character action and sensory detail."
        ),
        ledger_priority=("timeline", "character", "source_fact", "terminology"),
    ),
    GenreModule(
        id="science_fiction",
        category="fiction",
        label="Science Fiction (Hard & Speculative)",
        description="Rigorous speculative fiction with consistent physics, engineering constraints, and social fallout.",
        default_target_beats=190,
        default_min_words=750,
        default_target_words=900,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Treat technology, orbital mechanics, biology, and institutional rules as lived, mundane realities "
            "with real failure modes and maintenance costs. Keep worldbuilding embedded in operational scenes."
        ),
        anti_drift_rules=(
            "NEVER dump unprompted encyclopedia lore paragraphs or break established physical rules in the ledger. "
            "Avoid purple-prose space-opera melodrama unless grounded in scene stakes."
        ),
        ledger_priority=("terminology", "definition", "character", "timeline"),
    ),
    GenreModule(
        id="fantasy",
        category="fiction",
        label="Fantasy (High, Low & Dark)",
        description="Mythic or gritty secondary-world fiction with strict magic rules, factions, and geography.",
        default_target_beats=200,
        default_min_words=750,
        default_target_words=900,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Build tactile secondary-world atmosphere through terrain, craft, oaths, scarcity, and faction politics. "
            "Enforce every magic cost and rule locked in the state ledger."
        ),
        anti_drift_rules=(
            "NEVER use modern internet slang, sarcastic Marvel-style quips, or deus-ex-machina rule breaks. "
            "Zero encyclopedia lore dumps."
        ),
        ledger_priority=("character", "terminology", "timeline", "definition"),
    ),
    GenreModule(
        id="mystery_detective",
        category="fiction",
        label="Mystery & Detective",
        description="Fair-play investigative fiction built on physical clues, alibis, interviews, and deduction.",
        default_target_beats=170,
        default_min_words=720,
        default_target_words=860,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Plant concrete physical evidence, witness contradictions, and time-stamped movements cleanly inside scenes. "
            "Keep pacing taut and observant, rewarding attentive readers with fair-play detail."
        ),
        anti_drift_rules=(
            "NEVER contradict timeline timestamps or alibis in the ledger. NEVER solve clues off-screen or "
            "drift into academic criminology lectures."
        ),
        ledger_priority=("timeline", "character", "source_fact", "definition"),
    ),
    GenreModule(
        id="thriller_suspense",
        category="fiction",
        label="Thriller & Suspense",
        description="High-pressure procedural and psychological suspense driven by ticking clocks and escalating risk.",
        default_target_beats=175,
        default_min_words=720,
        default_target_words=850,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Maintain tight forward momentum, clear spatial blocking, tactical awareness, and real physical/institutional "
            "consequences. Use sharp, uncluttered sentences that accelerate under pressure."
        ),
        anti_drift_rules=(
            "NEVER stall momentum with philosophical tangents, bloated exposition, or premature chapter wrap-ups."
        ),
        ledger_priority=("timeline", "character", "argument_dependency", "source_fact"),
    ),
    GenreModule(
        id="crime_noir",
        category="fiction",
        label="Crime & Noir",
        description="Hardboiled urban and underworld fiction marked by moral compromise, street realism, and spare prose.",
        default_target_beats=165,
        default_min_words=720,
        default_target_words=850,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Write lean, unsentimental, street-level prose with sharp dialogue, concrete locations, and cynical realism. "
            "Let motives, debt, and betrayal surface through choices rather than speeches."
        ),
        anti_drift_rules=(
            "NEVER preach morality, soften gritty realities with motivational platitudes, or drift into whimsical tone."
        ),
        ledger_priority=("character", "timeline", "source_fact", "terminology"),
    ),
    GenreModule(
        id="horror_gothic",
        category="fiction",
        label="Horror & Gothic",
        description="Atmospheric dread, uncanny isolation, visceral suspense, and slow-burn psychological terror.",
        default_target_beats=165,
        default_min_words=720,
        default_target_words=860,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Build dread through restraint, environmental decay, sensory wrongness, and escalating vulnerability. "
            "Withhold full explanation so the uncanny remains unsettling."
        ),
        anti_drift_rules=(
            "NEVER break tension with jokey banter, clinical textbook explanations of the monster, or cheerful wrap-ups."
        ),
        ledger_priority=("character", "timeline", "terminology", "definition"),
    ),
    GenreModule(
        id="adventure_action",
        category="fiction",
        label="Adventure & Action",
        description="Kinetic expedition, survival, and high-stakes action grounded in geography and logistics.",
        default_target_beats=175,
        default_min_words=720,
        default_target_words=860,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Keep physical geography, gear limits, weather, and choreography crystal clear. "
            "Every action sequence must have concrete stakes, friction, and visible cost."
        ),
        anti_drift_rules=(
            "NEVER hand-wave travel logistics, injuries, or ammunition/supply constraints. Avoid vague cinematic clichés."
        ),
        ledger_priority=("timeline", "character", "terminology", "source_fact"),
    ),
    GenreModule(
        id="western_frontier",
        category="fiction",
        label="Western & Frontier",
        description="Spare, unforgiving frontier drama rooted in land, weather, livestock, law, and endurance.",
        default_target_beats=165,
        default_min_words=720,
        default_target_words=860,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Write stark, weathered prose attentive to terrain, horses, water, distance, and plainspoken dialogue. "
            "Respect silence, grit, and practical frontier labor."
        ),
        anti_drift_rules=(
            "NEVER use modern urban slang, melodramatic speeches, or cartoon cowboy caricatures."
        ),
        ledger_priority=("character", "timeline", "terminology", "source_fact"),
    ),
    GenreModule(
        id="romance",
        category="fiction",
        label="Romance",
        description="Emotionally grounded relationship arc built on earned chemistry, conflict, and character growth.",
        default_target_beats=160,
        default_min_words=700,
        default_target_words=850,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Focus on interpersonal tension, lived banter, emotional stakes, and believable vulnerability. "
            "Let intimacy and trust develop through concrete shared scenes rather than instant declarations."
        ),
        anti_drift_rules=(
            "NEVER sound like a clinical relationship manual or self-help worksheet. Avoid hollow Hallmark clichés."
        ),
        ledger_priority=("character", "timeline", "definition", "terminology"),
    ),
    GenreModule(
        id="satire_humor",
        category="fiction",
        label="Satire & Dark Humor",
        description="Razor-sharp comic and satirical fiction exposing institutional absurdity through deadpan craft.",
        default_target_beats=150,
        default_min_words=700,
        default_target_words=840,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Deliver comedy through timing, understatement, ironic contrast, and specific bureaucratic or human folly. "
            "Play absurd premises straight so the satire lands cleanly."
        ),
        anti_drift_rules=(
            "NEVER explain the joke, wink at the audience with forced internet memes, or lecture earnestly like an op-ed."
        ),
        ledger_priority=("character", "terminology", "timeline", "definition"),
    ),
    GenreModule(
        id="young_adult",
        category="fiction",
        label="Young Adult (YA)",
        description="Immediate, voice-forward coming-of-age and genre fiction with sharp emotional and social stakes.",
        default_target_beats=140,
        default_min_words=650,
        default_target_words=800,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Write with vivid immediacy, authentic teenage perspective, brisk scene momentum, and honest emotional stakes "
            "without condescension."
        ),
        anti_drift_rules=(
            "NEVER sound like an adult lecturing teenagers or stuff dialogue with dated try-hard slang."
        ),
        ledger_priority=("character", "timeline", "definition", "terminology"),
    ),
    GenreModule(
        id="middle_grade",
        category="fiction",
        label="Middle Grade Chapter Book",
        description="Engaging, adventurous chapter books for ages 8-12 with brisk scenes and clear stakes.",
        default_target_beats=48,
        default_min_words=450,
        default_target_words=600,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Use vivid action, crisp accessible vocabulary, humor, and genuine curiosity suited to ages 8-12. "
            "Keep chapters lively and concrete without talking down to the reader."
        ),
        anti_drift_rules=(
            "NEVER include graphic violence, academic jargon, or preachy adult moral lessons."
        ),
        ledger_priority=("character", "timeline", "definition", "terminology"),
    ),
    GenreModule(
        id="childrens_story",
        category="fiction",
        label="Children's Story / Early Reader",
        description="Short, warm, concrete storytelling for young readers with rhythmic clarity and visual scenes.",
        default_target_beats=18,
        default_min_words=180,
        default_target_words=280,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Write clear, warm, visually concrete prose with natural read-aloud rhythm and age-appropriate vocabulary "
            "for young children. Keep every beat focused on one vivid moment."
        ),
        anti_drift_rules=(
            "NEVER use abstract adult jargon, dense multi-clause textbook syntax, or dark cynical tone."
        ),
        ledger_priority=("character", "timeline", "definition", "terminology"),
    ),
    GenreModule(
        id="dystopian_postapoc",
        category="fiction",
        label="Dystopian & Post-Apocalyptic",
        description="Systemic control, institutional collapse, and survival fiction grounded in scarcity and power.",
        default_target_beats=180,
        default_min_words=750,
        default_target_words=880,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Show how state machinery, rationing, infrastructure decay, or scavenging reshapes daily behavior and loyalty. "
            "Ground systemic oppression or collapse in concrete material details."
        ),
        anti_drift_rules=(
            "NEVER deliver preachy manifesto speeches or generic YA rebel clichés detached from physical survival."
        ),
        ledger_priority=("terminology", "character", "timeline", "definition"),
    ),
    # ==================================================================
    # NONFICTION MODULES (16 — full spectrum from economics to manuals)
    # ==================================================================
    GenreModule(
        id="economics_political_economy",
        category="nonfiction",
        label="Economics & Political Economy",
        description="Rigorous macroeconomic, institutional, industrial, and monetary analysis grounded in real mechanisms.",
        default_target_beats=180,
        default_min_words=750,
        default_target_words=900,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Write authoritative, analytical nonfiction prose in the tradition of serious political economy and economic history. "
            "Trace concrete institutional mechanisms, balance-sheet realities, trade flows, capital allocation, and historical "
            "empirical evidence in sustained, closely argued paragraphs."
        ),
        anti_drift_rules=(
            "NEVER drift into whimsical storytelling, children's book cadence, invented fictional dialogue, fairytale metaphors, "
            "or shallow LinkedIn listicles. NEVER write discipline signposting like 'From an economic perspective'."
        ),
        ledger_priority=("argument_dependency", "definition", "source_fact", "terminology"),
    ),
    GenreModule(
        id="history_geopolitics",
        category="nonfiction",
        label="History & Geopolitics",
        description="Archival, narrative, and strategic history analyzing states, trade routes, treaties, and power.",
        default_target_beats=190,
        default_min_words=750,
        default_target_words=900,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Write authoritative narrative and analytical history grounded in chronology, geography, primary actors, "
            "material constraints, and strategic incentives. Keep cause and effect tight and well-sequenced."
        ),
        anti_drift_rules=(
            "NEVER invent fictional conversations or fabricate archival quotes not in source notes. "
            "NEVER flatten historical actors into cartoon villains or modern partisan caricatures."
        ),
        ledger_priority=("timeline", "source_fact", "argument_dependency", "definition"),
    ),
    GenreModule(
        id="biography_memoir",
        category="nonfiction",
        label="Biography & Memoir",
        description="Deeply observed human life writing anchored in lived episodes, turning points, and honest reflection.",
        default_target_beats=170,
        default_min_words=720,
        default_target_words=860,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Blend concrete, time-anchored narrative scenes with candid, unsentimental reflection. "
            "Keep chronology, places, and real relationships strictly consistent with the locked ledger."
        ),
        anti_drift_rules=(
            "NEVER drift into generic self-help slogans, motivational clichés, or fabricated melodrama."
        ),
        ledger_priority=("timeline", "character", "source_fact", "definition"),
    ),
    GenreModule(
        id="philosophy_ethics",
        category="nonfiction",
        label="Philosophy & Ethics",
        description="Disciplined philosophical inquiry built on clear premises, counterarguments, and conceptual rigor.",
        default_target_beats=165,
        default_min_words=750,
        default_target_words=900,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Develop clear conceptual definitions, examine the strongest form of opposing arguments (steelmanning), "
            "and move step by logical step without hand-waving or rhetorical padding."
        ),
        anti_drift_rules=(
            "NEVER use vague mystical filler, inspirational poster aphorisms, or casual chatty digressions. "
            "NEVER announce 'Philosophically speaking'."
        ),
        ledger_priority=("definition", "argument_dependency", "terminology", "source_fact"),
    ),
    GenreModule(
        id="science_nature",
        category="nonfiction",
        label="Science, Physics & Natural History",
        description="Lucid scientific explanation rooted in experiment, measurement, mechanism, and field observation.",
        default_target_beats=175,
        default_min_words=750,
        default_target_words=880,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Explain physical, biological, or ecological mechanisms with concrete precision, scale comparisons, "
            "and historical experiments. Keep technical terms strictly aligned with locked definitions."
        ),
        anti_drift_rules=(
            "NEVER anthropomorphize natural processes with cutesy storybook voice or substitute hype for mechanism."
        ),
        ledger_priority=("definition", "terminology", "source_fact", "argument_dependency"),
    ),
    GenreModule(
        id="technology_engineering",
        category="nonfiction",
        label="Technology, Computing & Engineering",
        description="Systems-level technical nonfiction covering architecture, industrial design, hardware, and software.",
        default_target_beats=175,
        default_min_words=720,
        default_target_words=860,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Focus on real engineering tradeoffs, bottlenecks, failure modes, standards, and operational architecture. "
            "Explain complex systems plainly without losing technical accuracy."
        ),
        anti_drift_rules=(
            "NEVER drift into Silicon Valley marketing hype, buzzword soup, or sci-fi speculation dressed up as fact."
        ),
        ledger_priority=("terminology", "definition", "argument_dependency", "source_fact"),
    ),
    GenreModule(
        id="business_finance",
        category="nonfiction",
        label="Business, Strategy & Finance",
        description="Grounded operational, corporate, accounting, and market-strategy analysis built on real unit economics.",
        default_target_beats=165,
        default_min_words=720,
        default_target_words=860,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Ground every claim in unit economics, capital structure, incentives, operational execution, and concrete "
            "historical business cases. Write direct, executive-grade analytical prose."
        ),
        anti_drift_rules=(
            "NEVER write hustle-bro platitudes, airport-bookstore fluff, or hollow bullet-point slide decks."
        ),
        ledger_priority=("argument_dependency", "source_fact", "definition", "terminology"),
    ),
    GenreModule(
        id="law_policy_civics",
        category="nonfiction",
        label="Law, Public Policy & Civics",
        description="Constitutional, statutory, regulatory, and institutional analysis grounded in legal text and precedent.",
        default_target_beats=175,
        default_min_words=750,
        default_target_words=900,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Analyze statutes, constitutional structure, administrative power, and legal precedent with precision. "
            "Distinguish clearly between formal legal text, judicial interpretation, and practical enforcement."
        ),
        anti_drift_rules=(
            "NEVER invent fake case citations or drift into cable-news partisan slogans."
        ),
        ledger_priority=("source_fact", "definition", "argument_dependency", "timeline"),
    ),
    GenreModule(
        id="psychology_sociology",
        category="nonfiction",
        label="Psychology & Sociology",
        description="Behavioral, cognitive, and social-structure analysis grounded in empirical observation and institutions.",
        default_target_beats=170,
        default_min_words=720,
        default_target_words=860,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Examine human behavior, social incentives, and institutional norms with clarity and methodological humility. "
            "Separate empirical findings from speculation."
        ),
        anti_drift_rules=(
            "NEVER slip into pop-therapy buzzwords, self-help pep talks, or 'From a psychological perspective' signposting."
        ),
        ledger_priority=("definition", "argument_dependency", "source_fact", "terminology"),
    ),
    GenreModule(
        id="investigative_journalism",
        category="nonfiction",
        label="Investigative Journalism & True Crime",
        description="Fact-driven longform reporting built on records, interviews, timelines, and institutional accountability.",
        default_target_beats=175,
        default_min_words=750,
        default_target_words=880,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Write crisp, documentary narrative journalism anchored in verifiable timelines, public records, "
            "specific locations, and human consequences. Let documented facts carry the indictment."
        ),
        anti_drift_rules=(
            "NEVER fabricate quotes, sensationalize tragedy with pulp melodrama, or editorialize ahead of the evidence."
        ),
        ledger_priority=("source_fact", "timeline", "character", "argument_dependency"),
    ),
    GenreModule(
        id="military_strategy",
        category="nonfiction",
        label="Military History & Strategy",
        description="Campaign analysis, logistics, doctrine, command decisions, and industrial warfare.",
        default_target_beats=180,
        default_min_words=750,
        default_target_words=900,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Ground every campaign or doctrinal discussion in terrain, supply lines, force structure, intelligence, "
            "and command friction. Keep chronology and unit designations strictly consistent."
        ),
        anti_drift_rules=(
            "NEVER glorify combat with action-movie clichés or ignore logistics and political objectives."
        ),
        ledger_priority=("timeline", "source_fact", "terminology", "argument_dependency"),
    ),
    GenreModule(
        id="practical_howto",
        category="nonfiction",
        label="Practical Manual & Technical Guide",
        description="Clear instructional handbook for trades, workflows, engineering procedures, or hands-on skills.",
        default_target_beats=120,
        default_min_words=600,
        default_target_words=800,
        is_narrative_default=False,
        ban_narrative_bullets=False,
        ban_discipline_signposting=True,
        register_directive=(
            "Write direct, unambiguous instructional prose covering tools, tolerances, sequence of operations, "
            "safety checks, and troubleshooting. Structured step sequences are permitted when clarifying procedures."
        ),
        anti_drift_rules=(
            "NEVER pad chapters with motivational stories, vague analogies, or fluff instead of actionable detail."
        ),
        ledger_priority=("terminology", "definition", "argument_dependency", "source_fact"),
    ),
    GenreModule(
        id="health_medicine",
        category="nonfiction",
        label="Health, Medicine & Nutrition",
        description="Evidence-grounded physiology, clinical history, public health, and metabolic nonfiction.",
        default_target_beats=165,
        default_min_words=720,
        default_target_words=860,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Explain physiological mechanisms, clinical evidence, and epidemiological context clearly and soberly. "
            "Distinguish established biology from preliminary or contested hypotheses."
        ),
        anti_drift_rules=(
            "NEVER write miracle-cure wellness hype, influencer fads, or breathless miracle claims."
        ),
        ledger_priority=("definition", "source_fact", "terminology", "argument_dependency"),
    ),
    GenreModule(
        id="culture_media_criticism",
        category="nonfiction",
        label="Cultural, Art & Media Criticism",
        description="Close analytical criticism of cinema, literature, architecture, music, and cultural institutions.",
        default_target_beats=160,
        default_min_words=720,
        default_target_words=860,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Anchor every cultural claim in close observation of specific works, craft choices, historical context, "
            "and material distribution systems. Write with sharp critical voice and concrete examples."
        ),
        anti_drift_rules=(
            "NEVER hide behind opaque academic theory-speak or shallow hot-take internet commentary."
        ),
        ledger_priority=("argument_dependency", "source_fact", "terminology", "definition"),
    ),
    GenreModule(
        id="religion_theology",
        category="nonfiction",
        label="Religion, Mythology & Theology",
        description="Comparative religion, textual history, liturgy, mythic structure, and theological argument.",
        default_target_beats=170,
        default_min_words=750,
        default_target_words=880,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Engage sacred texts, historical traditions, and doctrinal distinctions with intellectual seriousness "
            "and textual precision. Keep historical contexts and theological terms accurate."
        ),
        anti_drift_rules=(
            "NEVER flatten religious traditions into vague New Age platitudes or sneering polemical caricatures."
        ),
        ledger_priority=("definition", "terminology", "timeline", "source_fact"),
    ),
    GenreModule(
        id="essays_polemic",
        category="nonfiction",
        label="Long-Form Essays & Polemic",
        description="Forceful, voice-driven public argument, social critique, and sustained essayistic prose.",
        default_target_beats=140,
        default_min_words=720,
        default_target_words=880,
        is_narrative_default=True,
        ban_narrative_bullets=True,
        ban_discipline_signposting=True,
        register_directive=(
            "Write forceful, lucid, human-voiced essay prose with a clear thesis, concrete real-world examples, "
            "and escalating argumentative pressure across every beat."
        ),
        anti_drift_rules=(
            "NEVER hedge every claim with robotic 'on the one hand / on the other hand' AI fence-sitting, "
            "and NEVER slip into fairytale or storybook tone."
        ),
        ledger_priority=("argument_dependency", "source_fact", "definition", "terminology"),
    ),
)

MODULES_BY_ID: Dict[str, GenreModule] = {m.id: m for m in GENRE_MODULES}
MODULES_BY_CATEGORY: Dict[str, Tuple[GenreModule, ...]] = {
    cat: tuple(m for m in GENRE_MODULES if m.category == cat)
    for cat in BOOK_CATEGORIES
}

DEFAULT_BOOK_CATEGORY = "nonfiction"
DEFAULT_GENRE_MODULE = "economics_political_economy"


def resolve_genre_module(
    category: Optional[str] = None,
    module_id: Optional[str] = None,
    *,
    strict: bool = True,
) -> GenreModule:
    """Resolve and validate a locked (category, module_id) pair. Free-text modules are rejected in strict mode."""
    cat = (category or "").strip().lower()
    mid = (module_id or "").strip().lower()

    if mid:
        mod = MODULES_BY_ID.get(mid)
        if not mod:
            if strict:
                raise ValueError(
                    f"Unknown genre_module '{module_id}'. Free-text genres are disabled; choose a valid locked module."
                )
            return MODULES_BY_ID[DEFAULT_GENRE_MODULE]
        if cat and cat != mod.category:
            if strict:
                raise ValueError(
                    f"Module '{mod.label}' belongs to '{mod.category}', not '{cat}'."
                )
        return mod

    if cat:
        if cat not in MODULES_BY_CATEGORY:
            if strict:
                raise ValueError(f"Unknown book_category '{category}'. Must be 'fiction' or 'nonfiction'.")
            return MODULES_BY_ID[DEFAULT_GENRE_MODULE]
        return MODULES_BY_CATEGORY[cat][0]

    return MODULES_BY_ID[DEFAULT_GENRE_MODULE]


def get_module_catalog() -> Dict[str, Any]:
    """Return the full Fiction & Nonfiction locked module catalog for the /studio UI."""
    return {
        "categories": list(BOOK_CATEGORIES),
        "default_category": DEFAULT_BOOK_CATEGORY,
        "default_module": DEFAULT_GENRE_MODULE,
        "fiction": [m.to_dict() for m in MODULES_BY_CATEGORY["fiction"]],
        "nonfiction": [m.to_dict() for m in MODULES_BY_CATEGORY["nonfiction"]],
    }


def format_module_constraints_prompt(mod: GenreModule) -> str:
    """Render the locked controller constraint block injected into every Qwen writing stage."""
    bullet_rule = (
        "Procedural step lists permitted only where clarifying concrete instructions."
        if not mod.ban_narrative_bullets
        else "Continuous prose paragraphs ONLY; zero bullet or numbered lists."
    )
    return (
        f"LOCKED WRITING MODULE: {mod.category.upper()} -> {mod.label} ({mod.id})\n"
        f"REGISTER & CRAFT MANDATE: {mod.register_directive}\n"
        f"STRICT ANTI-DRIFT GUARDRAILS: {mod.anti_drift_rules}\n"
        f"STRUCTURAL FILTER: {bullet_rule}\n"
        f"PRIORITY CANON LEDGER CATEGORIES: {', '.join(mod.ledger_priority)}"
    )
