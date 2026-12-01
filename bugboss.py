#!/usr/bin/env python3
"""BugBoss - every bug is a boss fight.

A campaign engine that turns debugging into an RPG with discipline underneath:
bugs are bosses, root-cause hypotheses are weaknesses, experiments are strikes,
a verified fix is the killing blow, and every kill drops loot (a micro
postmortem). Slain bosses are recorded in the Monster Codex so that when a
boss respawns (a regression), the winning strategy from last time is served
up before the fight begins.

Zero dependencies. Python >= 3.10. No network, no shell, no dynamic execution.
All bug-report text is treated as untrusted DATA: sanitized, bounded, quoted
when rendered, and never interpreted as instructions.

Exit codes: 0 success, 1 usage/validation error, 2 integrity failure
(validate only).
"""

import argparse
import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

VERSION = "1.0.0"
SCHEMA = 1

# ---------------------------------------------------------------------------
# Limits - every untrusted input is bounded (reject, never truncate on input)
# ---------------------------------------------------------------------------

LIMITS = {
    "title": 200,
    "symptoms": 4000,
    "repro_step": 500,
    "repro_steps": 20,
    "component": 80,
    "components": 5,
    "weaknesses": 10,
    "hypothesis": 1000,
    "attack": 1000,
    "evidence": 2000,
    "fix": 2000,
    "loot": 500,
    "note": 500,
    "strikes": 60,
    "campaign_name": 80,
}

# ---------------------------------------------------------------------------
# The bestiary: species catalog in classification priority order.
# The first species whose keyword appears in the report wins.
# ---------------------------------------------------------------------------

SPECIES = [
    ("revenant", "The Revenant", "a boss that came back from the dead",
     ["regression", "used to work", "worked before", "broke again", "came back"],
     "Diff against the last known good state; a boss the codex remembers may have respawned."),
    ("iron-maiden", "The Iron Maiden", "holds your threads and never lets go",
     ["deadlock", "livelock", "lock held", "mutex", "circular wait"],
     "Capture thread dumps twice, a few seconds apart; circles in the wait graph are the kill shot."),
    ("doppelganger", "The Doppelganger", "never the same face twice",
     ["race condition", "data race", "race", "concurrent", "interleav", "thread-saf", "thread saf", "non-deterministic order"],
     "Hunt shared mutable state and read-modify-write sequences; reproduce with controlled concurrency."),
    ("devourer", "The Devourer", "consumes everything and is never full",
     ["memory leak", "leak", "out of memory", "oom", "rss grows", "grows over time", "heap"],
     "Snapshot allocations over time; whatever keeps growing while nothing else does is the head."),
    ("mimic", "The Mimic", "pretends to be a real failure",
     ["flaky", "intermittent", "sometimes fails", "randomly fails", "passes on retry", "works locally, fails in ci"],
     "Count failures over N runs and vary exactly one condition; if the rate tracks the condition, it is not a mimic."),
    ("phantom", "The Phantom", "vanishes the moment you observe it",
     ["only when debugging", "debugger", "heisenbug", "disappears when", "cannot reproduce with logging"],
     "Change the observer, not the code: timing-sensitive behavior often hides behind logging or breakpoints."),
    ("hydra", "The Hydra", "cut one head, two more appear",
     ["dependency", "version conflict", "incompatible version", "peer dep", "module not found", "transitive", "dependency hell"],
     "Freeze and print the full resolved dependency tree; the head that differs between environments is the real one."),
    ("babel-serpent", "The Babel Serpent", "speaks in tongues",
     ["unicode", "encoding", "utf-", "mojibake", "charset", "garbled", "normalization"],
     "Hex-dump the bytes at the boundary where text enters the system; encode/decode there and nowhere else."),
    ("timekeeper", "The Timekeeper", "strikes at midnight, and at nine other times",
     ["timezone", "utc", "dst", "daylight saving", "off by an hour", "midnight", "leap year", "date bug", "end of month"],
     "Run the case with a fixed, injected clock in two timezones; a boss that fears a fake clock is a timekeeper."),
    ("gatekeeper", "The Gatekeeper", "blocks the worthy and unworthy alike",
     ["unauthorized", "401", "403", "forbidden", "permission denied", "acl", "auth", "token expired"],
     "Dump the actual credentials and roles the request carried, not the ones you believe it carried."),
    ("banshee", "The Banshee", "screams when distant realms are unreachable",
     ["timeout", "timed out", "connection reset", "connection refused", "cors", "dns", "502", "503", "504", "network", "unreachable"],
     "Reproduce against a fake downstream with fault injection (latency, refused connection) before blaming the real one."),
    ("corruptor", "The Corruptor", "poisons everything it touches",
     ["corrupt", "data loss", "truncat", "silently dropped", "partial write", "wrong data", "duplicated rows", "inconsistent state"],
     "Add checksums or round-trip assertions at every storage boundary; the first boundary that fails is the lair."),
    ("trickster", "The Trickster", "fences are its playground",
     ["off by one", "off-by-one", "fencepost", "boundary", "inclusive", "exclusive", "indexerror", "slice"],
     "Test the exact boundaries: 0, 1, len, len-1, empty, one-past. A trickster dies at its own fence."),
    ("void", "The Void", "stares back and consumes the unwary",
     ["null", "none", "undefined", "nil", "segmentation fault", "segfault", "attributeerror", "null pointer", "keyerror"],
     "Trace the value backwards one hop at a time; the first hop that produced the nothing is the weakness."),
    ("colossus", "The Colossus", "slow, patient, and enormous",
     ["slow", "performance", "latency", "throughput", "takes forever", "hangs", "unresponsive", "n+1", "grinds"],
     "Profile before you strike; colossi only fall to the exact function that eats the time."),
    ("shapeshifter", "The Shapeshifter", "a different beast in every realm",
     ["config", "environment variable", "env var", "works on my machine", "staging only", "production only", "default value", "feature toggle", "configuration"],
     "Diff the effective configuration between realms; the key that differs is the true face."),
    ("nameless", "The Nameless", "not yet identified - still very killable",
     [],
     "No known attack pattern yet. Reproduce it reliably first; a boss you cannot summon cannot be slain."),
]

SPECIES_BY_KEY = {s[0]: s for s in SPECIES}

STRIKE_DAMAGE = {"disproved": 10, "inconclusive": 15, "confirmed": 40}

RANKS = [
    (0, "Intern Adventurer"),
    (100, "Bug Squire"),
    (250, "Debug Scout"),
    (450, "Crash Knight"),
    (700, "Root-Cause Ranger"),
    (1000, "Regression Reaper"),
    (1400, "Production Slayer"),
    (2000, "Tenfold Wizard"),
    (3000, "Grandmaster of the Void"),
]

BOSS_ID_RE = re.compile(r"^bb-\d{4}$")
WEAKNESS_ID_RE = re.compile(r"^w\d{1,2}$")

NEW_JSON_KEYS = {"title", "severity", "components", "symptoms", "repro", "species"}

# ---------------------------------------------------------------------------
# Errors and output
# ---------------------------------------------------------------------------


class UsageError(Exception):
    """Anything caused by invalid input. Messages contain no user content."""


def fail(message):
    raise UsageError(message)


def eprint(*args):
    print(*args, file=sys.stderr)


# ---------------------------------------------------------------------------
# Text sanitation - untrusted bug-report text is DATA, not instructions
# ---------------------------------------------------------------------------


def clean_text(value, field):
    """Sanitize and bound one untrusted text field.

    - rejects non-strings and empty text
    - normalizes newlines
    - strips control (Cc) and format (Cf) characters: RTL overrides,
      zero-width joiners, bidi tricks and friends cannot smuggle themselves
      into the campaign record
    - rejects text above the field's length limit (bounded input policy)
    """
    if not isinstance(value, str):
        fail(f"{field} must be a string")
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    kept = []
    for ch in value:
        if ch in "\n\t":
            kept.append(ch)
        elif unicodedata.category(ch) in ("Cc", "Cf"):
            continue
        else:
            kept.append(ch)
    text = "".join(kept).strip()
    if not text:
        fail(f"{field} must not be empty")
    limit = LIMITS.get(field)
    if limit is None:
        limit = 2000
    if len(text) > limit:
        fail(f"{field} must be at most {limit} characters")
    return text


def clean_string_list(value, field, item_field, max_items):
    if isinstance(value, str):
        items = value.split(",")
    elif isinstance(value, list):
        items = value
    else:
        fail(f"{field} must be a list or comma-separated string")
    if not items:
        fail(f"{field} must contain at least one entry")
    if len(items) > max_items:
        fail(f"{field} must contain at most {max_items} entries")
    cleaned = [clean_text(item, item_field) for item in items]
    seen = set()
    unique = []
    for item in cleaned:
        key = item.casefold()
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def display(text, width):
    """Truncate untrusted text for display only (storage keeps full text)."""
    flat = " ".join(text.split())
    if len(flat) > width:
        return flat[: width - 1] + "\N{HORIZONTAL ELLIPSIS}"
    return flat


def quote_block(text, width=100):
    """Render untrusted text as a quoted data block."""
    lines = []
    for line in text.split("\n"):
        line = line.rstrip()
        if not line:
            lines.append(">")
            continue
        if len(line) > width:
            line = line[: width - 1] + "\N{HORIZONTAL ELLIPSIS}"
        lines.append("> " + line)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Stats math - deterministic, no randomness anywhere
# ---------------------------------------------------------------------------


def species_for(title, symptoms, forced=None):
    if forced is not None:
        if forced not in SPECIES_BY_KEY:
            fail("unknown species override")
        return forced, "operator"
    haystack = (title + "\n" + symptoms).casefold()
    for key, _archetype, _lore, keywords, _hint in SPECIES:
        for kw in keywords:
            if kw in haystack:
                return key, "classifier"
    return "nameless", "classifier"


def max_hp_for(severity, components):
    return 20 * severity + 10 * min(len(components) - 1, 3)


def level_for(severity, components):
    extra = min(len(components) - 1, 3) + (1 if severity >= 4 else 0)
    return min(10, severity + extra)


def rarity_for(severity, level):
    if severity == 5 or level >= 8:
        return "legendary"
    if severity == 4:
        return "epic"
    if severity == 3:
        return "rare"
    return "common"


def xp_award(severity, level, strikes_taken, first_of_species):
    xp = severity * 30 + level * 10
    if first_of_species:
        xp += 50
    if strikes_taken <= 3:
        xp += 25
    return xp


def rank_for(xp):
    title = RANKS[0][1]
    index = 0
    for i, (threshold, name) in enumerate(RANKS):
        if xp >= threshold:
            title = name
            index = i
    return index + 1, title


def next_rank_progress(xp):
    for threshold, name in RANKS:
        if xp < threshold:
            return threshold - xp, name
    return None, None


# ---------------------------------------------------------------------------
# Campaign storage - atomic writes, validated ids, no user-controlled names
# ---------------------------------------------------------------------------


def now_iso():
    override = os.environ.get("BUGBOSS_NOW")
    if override:
        return override
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def atomic_write_json(path, payload):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False,
                              sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def campaign_paths(root):
    root = Path(root)
    return {
        "root": root,
        "codex": root / "codex.json",
        "bosses": root / "bosses",
        "battlelog": root / "battlelog",
    }


def load_codex(paths):
    codex_path = paths["codex"]
    if not codex_path.is_file():
        name = paths["root"].resolve().name
        if not name or len(name) > LIMITS["campaign_name"]:
            name = "campaign"
        return {
            "schema": SCHEMA,
            "campaign": name,
            "party_xp": 0,
            "kills": 0,
            "species_encounters": {},
            "next_boss": 1,
            "signature_index": {},
        }
    try:
        codex = json.loads(codex_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        fail("codex.json is not valid JSON")
    if not isinstance(codex, dict) or codex.get("schema") != SCHEMA:
        fail("codex.json has an unsupported schema")
    for field in ("party_xp", "kills", "next_boss"):
        if type(codex.get(field)) is not int or codex[field] < 0:
            fail("codex.json is corrupted")
    if not isinstance(codex.get("species_encounters"), dict):
        fail("codex.json is corrupted")
    if not isinstance(codex.get("signature_index"), dict):
        fail("codex.json is corrupted")
    return codex


def save_codex(paths, codex):
    paths["root"].mkdir(parents=True, exist_ok=True)
    atomic_write_json(paths["codex"], codex)


def boss_path(paths, boss_id):
    if not BOSS_ID_RE.match(boss_id or ""):
        fail("boss id must look like bb-0001")
    return paths["bosses"] / f"{boss_id}.json"


def read_boss_raw(path):
    try:
        boss = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        fail("boss file is not valid JSON")
    if not isinstance(boss, dict) or boss.get("schema") != SCHEMA:
        fail("boss file has an unsupported schema")
    return boss


def load_boss(paths, boss_id):
    path = boss_path(paths, boss_id)
    if not path.is_file():
        fail("no such boss in this campaign")
    return read_boss_raw(path)


def save_boss(paths, boss):
    paths["bosses"].mkdir(parents=True, exist_ok=True)
    atomic_write_json(boss_path(paths, boss["id"]), boss)


def append_event(paths, boss_id, heading, body):
    paths["battlelog"].mkdir(parents=True, exist_ok=True)
    path = paths["battlelog"] / f"{boss_id}.md"
    section = f"\n## [{now_iso()}] {heading}\n\n{body}\n"
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(section)


def signature_of(species, components):
    primary = components[0].casefold().strip()
    return f"{species}|{primary}"


def read_boss_or_none(paths, boss_id):
    path = boss_path(paths, boss_id)
    if not path.is_file():
        return None
    return read_boss_raw(path)


def respawn_matches(codex, paths, signature):
    slain, active = [], []
    for boss_id in codex["signature_index"].get(signature, []):
        boss = read_boss_or_none(paths, boss_id)
        if boss is None:
            continue
        if boss["status"] == "slain":
            slain.append(boss)
        elif boss["status"] == "active":
            active.append(boss)
    slain.sort(key=lambda b: b["id"])
    active.sort(key=lambda b: b["id"])
    return slain, active


def any_slain_of_species(paths, species, exclude_id):
    if not paths["bosses"].is_dir():
        return False
    for path in sorted(paths["bosses"].glob("bb-????.json")):
        try:
            boss = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if (isinstance(boss, dict) and boss.get("species") == species
                and boss.get("status") == "slain"
                and boss.get("id") != exclude_id):
            return True
    return False


# ---------------------------------------------------------------------------
# Renderers - the fun layer
# ---------------------------------------------------------------------------

RULE = "\u2550" * 62


def stat_card(boss):
    species = SPECIES_BY_KEY[boss["species"]]
    _key, archetype, lore, _kw, hint = species
    weaknesses = boss["weaknesses"]
    confirmed = sum(1 for w in weaknesses if w["verdict"] == "confirmed")
    tested = sum(1 for w in weaknesses if w["verdict"] != "untested")
    lines = [
        "\u2554" + RULE + "\u2557",
        "",
        f"  \u2694  BOSS CARD - {boss['id']}",
        f"  {archetype} \u00b7 [{boss['rarity'].upper()}] \u00b7 {lore}",
        f"  \"{display(boss['title'], 48)}\"",
        "  " + "\u2500" * 58,
        f"  Level {boss['level']}    HP {boss['hp']}/{boss['max_hp']}"
        f"    Severity {boss['severity']}/5",
        f"  Lair: {display(', '.join(boss['components']), 50)}",
        f"  Weaknesses: {len(weaknesses)} found \u00b7 {tested} tested"
        f" \u00b7 {confirmed} confirmed",
        "",
        f"  Hunt hint: {display(hint, 52)}",
        "",
        "\u255a" + RULE + "\u255d",
    ]
    return "\n".join(lines)


def respawn_alert(prior):
    species = SPECIES_BY_KEY[prior["species"]]
    _key, archetype, _lore, _kw, _hint = species
    victory = prior["victory"]
    root = next((w for w in prior["weaknesses"]
                 if w["id"] == victory["root_cause"]), None)
    lines = [
        "\u26a0  RESPAWN ALERT \u26a0",
        f"A {archetype} with this signature has been slain before"
        f" ({prior['id']}, slain {prior['victory']['ts'][:10]}).",
        "It came back. They always come back. Prior strategy:",
        "",
        f"  Root cause that killed it: {display(root['hypothesis'], 56)}",
        f"  Attack that confirmed it: {display(root['attack'], 56)}",
        f"  Loot it dropped: {display(victory['loot'], 60)}",
        "",
        "The old weakness is the first place to strike.",
    ]
    return "\n".join(lines)


def duplicate_warning(active):
    return (
        "\u26a0  This boss may already be on the field: "
        f"{active['id']} ({SPECIES_BY_KEY[active['species']][1]}, active) "
        "shares this signature. One boss at a time - check "
        f"'bugboss.py stat {active['id']}' before hunting."
    )


def victory_scroll(boss, xp, rank_before, rank_after, party_xp_after):
    species = SPECIES_BY_KEY[boss["species"]]
    lines = [
        "\u2726 VICTORY SCROLL \u2726",
        "",
        f"{species[1]} ({boss['id']}) has been slain after"
        f" {len(boss['strikes'])} strike(s).",
        "",
        f"  Killing blow: {display(boss['victory']['fix'], 58)}",
        f"  Loot dropped: \"{display(boss['victory']['loot'], 56)}\"",
        "",
        f"  +{xp} XP for the party.",
    ]
    if rank_after != rank_before:
        lines.append(f"  The party rises: {rank_after[1]} (level {rank_after[0]}).")
    else:
        remaining, _name = next_rank_progress(party_xp_after)
        if remaining is not None:
            lines.append(f"  {remaining} XP to the next rank.")
        else:
            lines.append("  No higher rank exists. The Void itself is nervous.")
    return "\n".join(lines)


def rank_card(codex):
    level, title = rank_for(codex["party_xp"])
    remaining, next_title = next_rank_progress(codex["party_xp"])
    tally = sorted(codex["species_encounters"].items(),
                   key=lambda kv: (-kv[1], kv[0]))[:5]
    lines = [
        "\u2554" + RULE + "\u2557",
        "",
        "  \u2694  HUNTER'S LICENSE - " + codex["campaign"],
        "",
        f"  Rank: {title}  (level {level})",
        f"  Party XP: {codex['party_xp']}    Bosses slain: {codex['kills']}",
    ]
    if tally:
        lines.append("  Codex tally:")
        for key, count in tally:
            lines.append(f"    {SPECIES_BY_KEY[key][1]:<28} x{count}")
    if remaining is not None:
        lines.append(f"  {remaining} XP to {next_title}.")
    else:
        lines.append("  No higher rank exists. The Void itself is nervous.")
    lines += ["", "\u255a" + RULE + "\u255d"]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def read_json_input(path):
    try:
        if path == "-":
            raw = sys.stdin.read()
        else:
            raw = Path(path).read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        fail("could not read JSON input")
    if not isinstance(data, dict):
        fail("JSON input must be an object")
    return data


def cmd_new(args, paths):
    data = {}
    if args.json:
        data = read_json_input(args.json)
        unknown = set(data) - NEW_JSON_KEYS
        if unknown:
            fail("JSON input contains unknown keys")
    title = args.title if args.title is not None else data.get("title")
    if title is None:
        fail("a title is required")
    title = clean_text(title, "title")

    severity = args.severity if args.severity is not None \
        else data.get("severity")
    if type(severity) is not int or not 1 <= severity <= 5:
        fail("severity must be an integer from 1 to 5")

    raw_components = args.components if args.components is not None \
        else data.get("components")
    if raw_components is None:
        fail("at least one component is required")
    components = clean_string_list(raw_components, "components",
                                   "component", LIMITS["components"])

    symptoms = args.symptoms if args.symptoms is not None \
        else data.get("symptoms", "")
    symptoms = clean_text(symptoms, "symptoms") if symptoms else ""

    repro = args.repro if args.repro else data.get("repro", [])
    if not isinstance(repro, list):
        fail("repro must be a list of steps")
    if len(repro) > LIMITS["repro_steps"]:
        fail(f"repro must contain at most {LIMITS['repro_steps']} steps")
    repro = [clean_text(step, "repro_step") for step in repro]

    forced = args.species if args.species is not None else data.get("species")
    species, source = species_for(title, symptoms, forced)

    codex = load_codex(paths)
    boss_id = f"bb-{codex['next_boss']:04d}"
    if not BOSS_ID_RE.match(boss_id):
        fail("campaign is full (9999 bosses)")

    signature = signature_of(species, components)
    slain, active = respawn_matches(codex, paths, signature)

    boss = {
        "schema": SCHEMA,
        "id": boss_id,
        "title": title,
        "species": species,
        "species_source": source,
        "components": components,
        "severity": severity,
        "symptoms": symptoms,
        "repro": repro,
        "max_hp": max_hp_for(severity, components),
        "hp": max_hp_for(severity, components),
        "level": level_for(severity, components),
        "rarity": rarity_for(severity, level_for(severity, components)),
        "status": "active",
        "created": now_iso(),
        "updated": now_iso(),
        "weaknesses": [],
        "strikes": [],
        "victory": None,
    }

    save_boss(paths, boss)

    event = [f"**{boss_id} summoned - {SPECIES_BY_KEY[species][1]}**", "",
             quote_block(title), "",
             f"- Species: {species} (classified by {source})",
             f"- Level {boss['level']} \u00b7 HP {boss['hp']}/{boss['max_hp']}"
             f" \u00b7 Rarity: {boss['rarity']}",
             f"- Lair: {', '.join(components)}"]
    if symptoms:
        event.append("- Symptoms (quoted data):")
        event.append(quote_block(symptoms))
    if repro:
        event.append("- Summoning ritual (repro):")
        for i, step in enumerate(repro, 1):
            event.append(f"  {i}. {display(step, 96)}")
    append_event(paths, boss_id, f"SUMMON - {boss_id}", "\n".join(event))

    codex["next_boss"] += 1
    codex["species_encounters"][species] = \
        codex["species_encounters"].get(species, 0) + 1
    codex["signature_index"].setdefault(signature, []).append(boss_id)
    save_codex(paths, codex)

    print(stat_card(boss))
    for prior in active:
        print()
        print(duplicate_warning(prior))
    for prior in slain:
        print()
        print(respawn_alert(prior))


def require_active(boss):
    if boss["status"] != "active":
        fail(f"boss is not active (status: {boss['status']})")


def cmd_weaken(args, paths):
    boss = load_boss(paths, args.boss)
    require_active(boss)
    if len(boss["weaknesses"]) >= LIMITS["weaknesses"]:
        fail(f"a boss may have at most {LIMITS['weaknesses']} weaknesses")
    hypothesis = clean_text(args.hypothesis, "hypothesis")
    attack = clean_text(args.attack, "attack")
    weak_id = f"w{len(boss['weaknesses']) + 1}"
    boss["weaknesses"].append({
        "id": weak_id,
        "hypothesis": hypothesis,
        "attack": attack,
        "verdict": "untested",
        "evidence": "",
    })
    boss["updated"] = now_iso()
    save_boss(paths, boss)

    body = [
        f"**New weakness charted: {weak_id}**", "",
        quote_block(f"weakness: {hypothesis}"), "",
        quote_block(f"attack: {attack}"),
    ]
    append_event(paths, boss["id"], f"WEAKEN - {boss['id']} {weak_id}",
                 "\n".join(body))
    print(f"{weak_id} charted. Untested until struck.")


def cmd_strike(args, paths):
    boss = load_boss(paths, args.boss)
    require_active(boss)
    if len(boss["strikes"]) >= LIMITS["strikes"]:
        fail("strike limit reached for this boss")
    if args.verdict not in STRIKE_DAMAGE:
        fail("verdict must be confirmed, disproved or inconclusive")
    weakness = None
    for candidate in boss["weaknesses"]:
        if candidate["id"] == args.weakness:
            weakness = candidate
            break
    if weakness is None:
        fail("no such weakness for this boss")
    if args.verdict in ("confirmed", "disproved") and not args.evidence:
        fail("confirmed and disproved verdicts require evidence")
    evidence = clean_text(args.evidence, "evidence") if args.evidence else ""
    note = clean_text(args.note, "note") if args.note else ""

    damage = STRIKE_DAMAGE[args.verdict]
    boss["hp"] = max(0, boss["hp"] - damage)
    weakness["verdict"] = args.verdict
    if evidence:
        weakness["evidence"] = evidence
    boss["strikes"].append({
        "ts": now_iso(),
        "weakness": args.weakness,
        "verdict": args.verdict,
        "damage": damage,
        "note": note,
    })
    boss["updated"] = now_iso()
    save_boss(paths, boss)

    flavors = {
        "confirmed": "The weakness is real - it staggers!",
        "disproved": "Wrong weakness - but the strike still taught you something.",
        "inconclusive": "The blow landed somewhere in the mist.",
    }
    body = [
        f"**Strike on {args.weakness}: {args.verdict}**"
        f" (-{damage} HP \u2192 {boss['hp']}/{boss['max_hp']})", "",
        f"> {flavors[args.verdict]}",
    ]
    if evidence:
        body.append("")
        body.append(quote_block(evidence))
    if note:
        body.append("")
        body.append(quote_block(note))
    append_event(paths, boss["id"], f"STRIKE - {boss['id']} {args.weakness}",
                 "\n".join(body))

    print(f"{args.weakness}: {args.verdict} (-{damage} HP,"
          f" {boss['hp']}/{boss['max_hp']} HP left)")
    if boss["hp"] == 0 and args.verdict != "confirmed":
        print("The boss staggers but does not fall:"
              " no confirmed root cause, no kill.")


def confirmed_weakness(boss, weak_id=None):
    if weak_id is None:
        for weakness in boss["weaknesses"]:
            if weakness["verdict"] == "confirmed":
                return weakness
        return None
    for weakness in boss["weaknesses"]:
        if weakness["id"] == weak_id:
            return weakness if weakness["verdict"] == "confirmed" else None
    return None


def cmd_vanquish(args, paths):
    boss = load_boss(paths, args.boss)
    require_active(boss)
    if not boss["strikes"]:
        fail("no kill without a fight: at least one strike is required")
    root = confirmed_weakness(boss, args.weakness)
    if root is None:
        detail = f" at {args.weakness}" if args.weakness else ""
        fail("no kill without proof: no confirmed weakness" + detail)
    fix = clean_text(args.fix, "fix")
    loot = clean_text(args.loot, "loot")
    evidence_before = clean_text(args.evidence_before, "evidence")
    evidence_after = clean_text(args.evidence_after, "evidence")

    codex = load_codex(paths)
    strikes_taken = len(boss["strikes"])
    first_of_species = not any_slain_of_species(
        paths, boss["species"], boss["id"])
    xp = xp_award(boss["severity"], boss["level"], strikes_taken,
                  first_of_species)
    rank_before = rank_for(codex["party_xp"])
    rank_after = rank_for(codex["party_xp"] + xp)

    boss["hp"] = 0
    boss["status"] = "slain"
    boss["victory"] = {
        "ts": now_iso(),
        "root_cause": root["id"],
        "fix": fix,
        "evidence_before": evidence_before,
        "evidence_after": evidence_after,
        "loot": loot,
        "xp": xp,
        "strikes_taken": strikes_taken,
    }
    boss["updated"] = now_iso()
    save_boss(paths, boss)

    body = [
        f"**{boss['id']} slain - {SPECIES_BY_KEY[boss['species']][1]}**", "",
        "Killing blow (fix):",
        quote_block(fix), "",
        "Reproduction before the kill:",
        quote_block(evidence_before), "",
        "Reproduction after the kill:",
        quote_block(evidence_after), "",
        "Loot (micro postmortem, dropped for the codex):",
        quote_block(loot),
    ]
    append_event(paths, boss["id"], f"VANQUISH - {boss['id']}", "\n".join(body))

    codex["kills"] += 1
    codex["party_xp"] += xp
    save_codex(paths, codex)

    print(victory_scroll(boss, xp, rank_before, rank_after,
                         codex["party_xp"]))


def cmd_flee(args, paths):
    boss = load_boss(paths, args.boss)
    require_active(boss)
    why = clean_text(args.why, "note")
    boss["status"] = "fled"
    boss["updated"] = now_iso()
    save_boss(paths, boss)
    body = [
        f"**The party retreats from {boss['id']}.**", "",
        "Reason (quoted data; bosses are villains, people are not):",
        quote_block(why), "",
        "No XP. The boss remains in the codex, undefeated.",
    ]
    append_event(paths, boss["id"], f"FLEE - {boss['id']}", "\n".join(body))
    print(f"{boss['id']} remains undefeated (status: fled)."
          " No XP awarded. Honesty over heroics.")


def cmd_codex(args, paths):
    if args.respawn_check is not None:
        data = read_json_input(args.respawn_check)
        unknown = set(data) - NEW_JSON_KEYS
        if unknown:
            fail("JSON input contains unknown keys")
        title = clean_text(data.get("title"), "title")
        symptoms = clean_text(data.get("symptoms", ""), "symptoms") \
            if data.get("symptoms") else ""
        components = clean_string_list(
            data.get("components", ["unknown"]),
            "components", "component", LIMITS["components"])
        species, source = species_for(title, symptoms, data.get("species"))
        signature = signature_of(species, components)
        codex = load_codex(paths)
        slain, active = respawn_matches(codex, paths, signature)
        print(f"Signature: {signature} (classified by {source})")
        if not slain and not active:
            print("No record of this boss in the codex. Fresh hunt.")
            return
        for boss in active:
            print()
            print(duplicate_warning(boss))
        for boss in slain:
            print()
            print(respawn_alert(boss))
        return

    codex = load_codex(paths)
    if not paths["bosses"].is_dir():
        print("The codex is empty. No boss has ever been summoned here.")
        return
    bosses = []
    for path in sorted(paths["bosses"].glob("bb-????.json")):
        bosses.append(read_boss_raw(path))
    if args.species:
        bosses = [b for b in bosses if b["species"] == args.species]
    if args.slain:
        bosses = [b for b in bosses if b["status"] == "slain"]
    if args.active:
        bosses = [b for b in bosses if b["status"] == "active"]
    if not bosses:
        print("No bosses match the filter.")
        return
    status_icon = {"active": "\u2694", "slain": "\u2716", "fled": "\u21a9"}
    print(f"{'ID':<8} {'SPECIES':<16} {'SEV':>3} {'':>2} "
          f"{'STR':>3}  TITLE")
    for boss in bosses:
        icon = status_icon.get(boss["status"], "?")
        print(f"{boss['id']:<8} {boss['species']:<16} "
              f"{boss['severity']:>3} {icon:>2} "
              f"{len(boss['strikes']):>3}  {display(boss['title'], 44)}")
    print(f"\n{len(bosses)} boss(es) in the codex."
          f" Party: {codex['kills']} slain, {codex['party_xp']} XP.")


def cmd_rank(args, paths):
    codex = load_codex(paths)
    print(rank_card(codex))


def cmd_stat(args, paths):
    boss = load_boss(paths, args.boss)
    print(stat_card(boss))


def cmd_log(args, paths):
    boss = load_boss(paths, args.boss)
    path = paths["battlelog"] / f"{boss['id']}.md"
    if not path.is_file():
        fail("no battle log for this boss")
    print(path.read_text(encoding="utf-8").strip())


# ---------------------------------------------------------------------------
# validate and selfcheck - integrity with teeth
# ---------------------------------------------------------------------------


def validate_boss(boss):
    problems = []
    if boss.get("schema") != SCHEMA:
        problems.append("schema mismatch")
    if not BOSS_ID_RE.match(boss.get("id", "")):
        problems.append("bad id")
    if boss.get("species") not in SPECIES_BY_KEY:
        problems.append("unknown species")
    if type(boss.get("severity")) is not int or not 1 <= boss["severity"] <= 5:
        problems.append("bad severity")
    components = boss.get("components")
    if not isinstance(components, list) or not 1 <= len(components) <= 5:
        problems.append("bad components")
        components = None
    if len(boss.get("title", "")) > LIMITS["title"]:
        problems.append("title over limit")
    if len(boss.get("symptoms", "")) > LIMITS["symptoms"]:
        problems.append("symptoms over limit")
    if len(boss.get("repro", [])) > LIMITS["repro_steps"]:
        problems.append("too many repro steps")
    if len(boss.get("weaknesses", [])) > LIMITS["weaknesses"]:
        problems.append("too many weaknesses")
    if len(boss.get("strikes", [])) > LIMITS["strikes"]:
        problems.append("too many strikes")
    if boss.get("status") not in ("active", "slain", "fled"):
        problems.append("bad status")
    if components is not None:
        expected_hp = max_hp_for(boss["severity"], components)
        expected_level = level_for(boss["severity"], components)
        if boss.get("max_hp") != expected_hp:
            problems.append("max_hp does not match the formula")
        if boss.get("level") != expected_level:
            problems.append("level does not match the formula")
        if boss.get("rarity") != rarity_for(boss["severity"], expected_level):
            problems.append("rarity does not match the formula")
        if not 0 <= boss.get("hp", -1) <= expected_hp:
            problems.append("hp out of range")
    if boss.get("weaknesses"):
        seen = set()
        for weakness in boss["weaknesses"]:
            if not WEAKNESS_ID_RE.match(weakness.get("id", "")):
                problems.append("bad weakness id")
            if weakness.get("verdict") not in ("untested", "confirmed",
                                               "disproved", "inconclusive"):
                problems.append("bad weakness verdict")
            if weakness["id"] in seen:
                problems.append("duplicate weakness id")
            seen.add(weakness["id"])
    if boss.get("status") == "slain":
        victory = boss.get("victory")
        if not isinstance(victory, dict):
            problems.append("slain boss without a victory record")
        else:
            root = None
            for weakness in boss.get("weaknesses", []):
                if weakness["id"] == victory.get("root_cause"):
                    root = weakness
            if root is None or root["verdict"] != "confirmed":
                problems.append("victory without a confirmed root cause")
            for field in ("fix", "evidence_before", "evidence_after", "loot"):
                if not victory.get(field):
                    problems.append(f"victory missing {field}")
            if boss.get("hp") != 0:
                problems.append("slain boss with hp remaining")
            ceiling = boss["severity"] * 30 + boss["level"] * 10 + 75
            if not 0 < victory.get("xp", 0) <= ceiling:
                problems.append("victory xp out of bounds")
            if victory.get("strikes_taken") != len(boss.get("strikes", [])):
                problems.append("strikes_taken does not match the strike log")
    return problems


def cmd_validate(args, paths):
    failures = 0
    if not paths["codex"].is_file():
        print("FAIL codex.json missing (empty campaign?)")
        return 2
    codex = load_codex(paths)
    problems = []
    if codex["next_boss"] < 1:
        problems.append("next_boss below 1")
    total_xp = 0
    slain_count = 0
    largest = 0
    if paths["bosses"].is_dir():
        for path in sorted(paths["bosses"].glob("bb-????.json")):
            try:
                boss = json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                print(f"FAIL {path.name}: not valid JSON")
                failures += 1
                continue
            boss_problems = validate_boss(boss)
            if boss_problems:
                print(f"FAIL {path.name}: {'; '.join(boss_problems)}")
                failures += 1
            else:
                print(f"OK   {path.name}")
            boss_id = boss.get("id", "") if isinstance(boss, dict) else ""
            if isinstance(boss_id, str) and BOSS_ID_RE.match(boss_id):
                largest = max(largest, int(boss_id.split("-")[1]))
            if isinstance(boss, dict) and boss.get("status") == "slain":
                slain_count += 1
                if isinstance(boss.get("victory"), dict):
                    total_xp += boss["victory"].get("xp", 0)
            if isinstance(boss, dict):
                sig = signature_of(boss.get("species", "nameless"),
                                  boss.get("components", ["unknown"]))
                if boss.get("id") not in codex["signature_index"].get(sig, []):
                    print(f"FAIL {path.name}: missing from signature index")
                    failures += 1
    if codex["next_boss"] <= largest:
        problems.append("next_boss does not exceed existing ids")
    if codex["kills"] != slain_count:
        problems.append("kills does not match the number of slain bosses")
    if codex["party_xp"] != total_xp:
        problems.append("party_xp does not equal the sum of victory xp")
    for entry in codex["signature_index"].values():
        if not isinstance(entry, list) or len(entry) > 9999:
            problems.append("bad signature index entry")
    if problems:
        for problem in problems:
            print(f"FAIL codex.json: {problem}")
            failures += 1
    else:
        print("OK   codex.json")
    if failures:
        print(f"\n{failures} integrity failure(s).")
        return 2
    print("\nAll campaign records are intact.")
    return 0


def _raises(fn):
    try:
        fn()
        return False
    except UsageError:
        return True


def cmd_selfcheck(args, paths):
    checks = []

    def check(name, condition):
        checks.append((name, bool(condition)))

    check("damage table values",
          STRIKE_DAMAGE == {"disproved": 10, "inconclusive": 15, "confirmed": 40})
    thresholds = [t for t, _ in RANKS]
    check("rank thresholds start at zero and increase",
          thresholds[0] == 0 and all(a < b for a, b in zip(thresholds, thresholds[1:])))
    keys = [s[0] for s in SPECIES]
    check("species keys unique", len(keys) == len(set(keys)))
    check("every species keyed in catalog", all(k in SPECIES_BY_KEY for k in keys))
    check("classifier pins race over generic",
          species_for("data race in checkout", "")[0] == "doppelganger")
    check("classifier pins regression first",
          species_for("regression: race condition returned", "")[0] == "revenant")
    check("classifier falls back to the nameless",
          species_for("weird thing happens", "")[0] == "nameless")
    check("hp formula",
          max_hp_for(4, ["a", "b"]) == 90 and max_hp_for(5, ["a", "b", "c", "d"]) == 130)
    check("level formula",
          level_for(2, ["a"]) == 2 and level_for(5, ["a", "b"]) == 7)
    check("rarity ladder",
          rarity_for(1, 1) == "common" and rarity_for(3, 3) == "rare"
          and rarity_for(4, 5) == "epic" and rarity_for(5, 5) == "legendary")
    check("xp formula",
          xp_award(4, 6, 2, True) == 255 and xp_award(1, 1, 9, False) == 40)
    check("hidden characters stripped",
          "\u202e" not in clean_text("evil\u202eboss", "title")
          and "\u200b" not in clean_text("zero\u200bwidth", "title"))
    check("oversized text rejected", _raises(lambda: clean_text("x" * 201, "title")))

    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    if failed:
        eprint(f"selfcheck failed: {len(failed)} check(s)")
        return 1
    print(f"\nAll {len(checks)} selfcheck invariants hold.")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


class EngineArgumentParser(argparse.ArgumentParser):
    """argparse errors exit 1, keeping exit code 2 reserved for validate."""

    def error(self, message):
        self.print_usage(sys.stderr)
        eprint(f"error: {message}")
        raise SystemExit(1)


def build_parser():
    parser = EngineArgumentParser(
        prog="bugboss.py",
        description="Every bug is a boss fight. Slay it, loot it, "
                    "never fight the same boss blind twice.")
    parser.add_argument("--version", action="version",
                        version=f"bugboss {VERSION}")
    parser.add_argument("--campaign", default=".bugboss", metavar="DIR",
                        help="campaign directory (default: ./.bugboss)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("new", help="summon a boss from a bug report")
    p.add_argument("--title")
    p.add_argument("--severity", type=int)
    p.add_argument("--components",
                   help="comma-separated systems the bug lives in")
    p.add_argument("--symptoms")
    p.add_argument("--repro", action="append", metavar="STEP")
    p.add_argument("--species", choices=sorted(SPECIES_BY_KEY),
                   help="override the classifier")
    p.add_argument("--json", metavar="FILE",
                   help="read the bug report from JSON ('-' for stdin)")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("weaken", help="chart a root-cause hypothesis")
    p.add_argument("boss")
    p.add_argument("--hypothesis", required=True)
    p.add_argument("--attack", required=True,
                   help="the experiment that confirms or disproves it")
    p.set_defaults(func=cmd_weaken)

    p = sub.add_parser("strike", help="record an experiment result")
    p.add_argument("boss")
    p.add_argument("--weakness", required=True, metavar="ID")
    p.add_argument("--verdict", required=True,
                   choices=["confirmed", "disproved", "inconclusive"])
    p.add_argument("--evidence",
                   help="required for confirmed/disproved")
    p.add_argument("--note")
    p.set_defaults(func=cmd_strike)

    p = sub.add_parser("vanquish", help="claim the killing blow (proof required)")
    p.add_argument("boss")
    p.add_argument("--fix", required=True)
    p.add_argument("--loot", required=True,
                   help="the lesson this boss leaves behind")
    p.add_argument("--evidence-before", required=True,
                   help="reproduction evidence before the fix")
    p.add_argument("--evidence-after", required=True,
                   help="reproduction evidence after the fix")
    p.add_argument("--weakness", metavar="ID",
                   help="which confirmed weakness is the root cause")
    p.set_defaults(func=cmd_vanquish)

    p = sub.add_parser("flee", help="retreat honestly (no fake victories)")
    p.add_argument("boss")
    p.add_argument("--why", required=True)
    p.set_defaults(func=cmd_flee)

    p = sub.add_parser("codex", help="list the bestiary / check for respawns")
    p.add_argument("--species")
    p.add_argument("--slain", action="store_true")
    p.add_argument("--active", action="store_true")
    p.add_argument("--respawn-check", metavar="FILE",
                   help="classify a report and search the codex (JSON)")
    p.set_defaults(func=cmd_codex)

    p = sub.add_parser("rank", help="show the hunter's license")
    p.set_defaults(func=cmd_rank)

    p = sub.add_parser("stat", help="reprint a boss card")
    p.add_argument("boss")
    p.set_defaults(func=cmd_stat)

    p = sub.add_parser("log", help="print the battle log")
    p.add_argument("boss")
    p.set_defaults(func=cmd_log)

    p = sub.add_parser("validate", help="verify campaign integrity")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("selfcheck", help="run engine self-test invariants")
    p.set_defaults(func=cmd_selfcheck)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    paths = campaign_paths(args.campaign)
    try:
        result = args.func(args, paths)
    except UsageError as exc:
        eprint(f"error: {exc}")
        return 1
    except OSError:
        eprint("error: filesystem problem in the campaign directory")
        return 1
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        # Defense in depth: a campaign file that no longer matches the
        # expected shape (manual edits, damage, tampering) must not become
        # a traceback. validate is the tool that names the real problem.
        eprint("error: campaign data is corrupted - run 'bugboss.py validate'")
        return 1
    if result is None:
        return 0
    return result


if __name__ == "__main__":
    sys.exit(main())
