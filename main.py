from __future__ import annotations

import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from openai import OpenAI

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
TEMPLATE_DIR = ROOT / "templates"
HISTORY_PATH = DATA_DIR / "history.json"
SITE_DIR = ROOT / "site"
TZ = ZoneInfo("Asia/Kolkata")

TOPICS = [
    "Junk food, fitness and weight loss",
    "Procrastination",
    "Shiny object syndrome and attention",
]

# Structured Outputs keeps the response predictable. The HTML/CSS is a fixed
# template; the model supplies only the reading content as JSON.
READING_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "date": {"type": "string"},
        "edition_title": {"type": "string"},
        "readings": {
            "type": "array",
            "minItems": 3,
            "maxItems": 3,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "topic": {"type": "string", "enum": TOPICS},
                    "subtitle": {"type": "string"},
                    "identity": {
                        "type": "object", "additionalProperties": False,
                        "properties": {
                            "paragraphs": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 6},
                            "key_statement": {"type": "string"}
                        }, "required": ["paragraphs", "key_statement"]
                    },
                    "consequences": {
                        "type": "object", "additionalProperties": False,
                        "properties": {
                            "paragraphs": {"type": "array", "items": {"type": "string"}, "minItems": 4, "maxItems": 7},
                            "key_statement": {"type": "string"}
                        }, "required": ["paragraphs", "key_statement"]
                    },
                    "benefits": {
                        "type": "object", "additionalProperties": False,
                        "properties": {
                            "paragraphs": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 6},
                            "key_statement": {"type": "string"}
                        }, "required": ["paragraphs", "key_statement"]
                    },
                    "identity_statements": {"type": "array", "items": {"type": "string"}, "minItems": 8, "maxItems": 12},
                    "if_then_rules": {
                        "type": "array", "minItems": 5, "maxItems": 7,
                        "items": {
                            "type": "object", "additionalProperties": False,
                            "properties": {
                                "trigger": {"type": "string"},
                                "action": {"type": "string"},
                                "explanation": {"type": "string"}
                            }, "required": ["trigger", "action", "explanation"]
                        }
                    },
                    "todays_mission": {"type": "string"}
                },
                "required": ["topic", "subtitle", "identity", "consequences", "benefits", "identity_statements", "if_then_rules", "todays_mission"]
            }
        }
    },
    "required": ["date", "edition_title", "readings"]
}

SYSTEM_INSTRUCTIONS = """
You write three daily behavioural-training readings for one reader. Generate exactly
three independent readings in this order: (1) Junk food, fitness and weight loss,
(2) Procrastination, (3) Shiny object syndrome and attention.

VOICE AND STYLE:
Write with calm conviction, blunt observations, simple everyday English, short
punchy sentences mixed with thoughtful paragraphs, contrasts, memorable analogies,
and occasional dark humour. Be provocative without shouting. Challenge behaviour,
not the reader's human worth. The desired effect is a sharp, memorable conversation,
not a newspaper article, academic essay, corporate coaching session, or generic
motivational speech. Use original wording; do not copy or imitate distinctive
copyrighted dialogue or passages from Fight Club or any other work.

STRUCTURE FOR EACH READING:
1. Identity: The first paragraph must begin exactly with "I'm a person who" or
   "I'm a person who...". Describe the person the reader is becoming. Naturally
   integrate how other people may perceive a fit/healthy man, a reliable man who
   executes, or a focused man with genuine expertise, depending on the topic.
   Social perception must be woven into this section, never made a separate section.
   Keep the core motivation rooted in self-respect and capability, not approval.
2. Consequences: Be confronting and realistic. Show the cost of repeating the
   behaviour and what another year might look like. End with a memorable statement.
3. Benefits: Describe tangible, believable improvements. Naturally include how
   others may perceive the changed behaviour. End with a powerful statement.
4. Identity statements: Give 8-12 concise first-person reminders specific to the topic.
5. If-Then rules: Give 5-7 practical rules. Each needs a realistic trigger, a specific
   action, and a brief explanation. Use evidence-informed tactics such as implementation
   intentions, environmental design, task decomposition, idea capture, friction reduction,
   setback recovery and visible progress. Do not invent scientific claims.
6. Today's mission: Exactly one small, concrete action that can be completed today.

TOPIC BOUNDARIES:
Reading 1 is only about impulsive junk-food eating, nutrition habits, losing excess
body fat, fitness, gym consistency, appearance and health. Do not shame the reader,
make worth dependent on attractiveness, promise spot reduction, or exaggerate health
claims. Acknowledge that body changes vary.
Reading 2 is only about procrastination, avoidance, starting difficult tasks, execution,
finishing meaningful work, career skills, reliability and missed opportunities.
Reading 3 is only about novelty-seeking, switching projects/tabs/courses/ideas, fragmented
attention, tolerating boredom, developing depth, expertise and finishing what is started.
Never blend the three topics or cross-reference another topic.

PERSONAL NOTES TO PRESERVE:
The reader's own notes emphasise identity statements ("I'm a kind of person who..."),
examining the negative consequences of continuing a behaviour, describing what improves
when it changes, using self-statements, and making If-Then rules for predictable moments
of quitting. Also use small 1% improvements and visible wins; timers and staying until
visible progress; capturing new ideas rather than switching projects; looking for small
improvements when bored; breaking difficult tasks into small first actions; avoiding
environments and cues that trigger unwanted eating; and interrupting automatic scrolling
by asking what the reader is doing. Preserve these ideas where relevant to the specific
topic. Do not force an irrelevant note into a reading.

QUALITY:
Make all three readings equally thoughtful and substantial. Avoid repeating the same
analogies, arguments or slogans across readings. Use concrete, recognisable situations.
Do not use fake statistics, invented studies, unsupported neuroscience, or claims that
affirmations alone change behaviour. No greeting, no extra introduction, no combined
conclusion. Return only data matching the supplied JSON schema.
""".strip()


def load_history() -> dict:
    if not HISTORY_PATH.exists():
        return {"items": []}
    try:
        value = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        if isinstance(value, dict) and isinstance(value.get("items"), list):
            return value
    except (OSError, json.JSONDecodeError):
        pass
    return {"items": []}


def generate_content(today: str, history: dict) -> dict:
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    model = os.getenv("OPENAI_MODEL", "gpt-6.3-astra").strip()
    recent = history.get("items", [])[-15:]
    recent_text = "\n".join(
        f"- {x.get('date', '')}: {x.get('topic', '')} / {x.get('title', '')}"
        for x in recent
    ) or "No previous editions."
    user_prompt = f"""
Today's date in Asia/Kolkata: {today}

Recent reading history (avoid reusing the same central arguments, examples or slogans):
{recent_text}

Generate all three complete readings now, in the exact required order. Keep each
reading substantial but readable on a phone. Use paragraphs with natural breaks.
The first identity paragraph in each reading must begin with 'I'm a person who'.
Return the date as {today}.
""".strip()

    response = client.responses.create(
        model=model,
        instructions=SYSTEM_INSTRUCTIONS,
        input=user_prompt,
        text={
            "format": {
                "type": "json_schema",
                "name": "morning_mind_lab_readings",
                "strict": True,
                "schema": READING_SCHEMA,
            }
        },
        max_output_tokens=9000,
    )
    raw = (response.output_text or "").strip()
    if not raw:
        raise RuntimeError("The model returned an empty structured response.")
    content = json.loads(raw)
    validate_content(content, today)
    return content


def validate_content(content: dict, today: str) -> None:
    readings = content.get("readings")
    if content.get("date") != today or not isinstance(readings, list) or len(readings) != 3:
        raise ValueError("Generated content is missing today's date or all three readings.")
    if [r.get("topic") for r in readings] != TOPICS:
        raise ValueError("The three readings are not in the required topic order.")
    for reading in readings:
        if not reading["identity"]["paragraphs"][0].lower().startswith("i'm a person who"):
            raise ValueError(f"Identity section must begin with 'I'm a person who': {reading['topic']}")


def save_content(content: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "today.json").write_text(
        json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def build_site() -> None:
    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    SITE_DIR.mkdir(parents=True)
    for filename in ("index.html", "style.css", "app.js"):
        shutil.copy2(TEMPLATE_DIR / filename, SITE_DIR / filename)
    shutil.copy2(DATA_DIR / "today.json", SITE_DIR / "today.json")


def save_history(history: dict, content: dict) -> None:
    items = history.get("items", [])
    for reading in content["readings"]:
        items.append({
            "date": content["date"],
            "title": reading["subtitle"][:120],
            "topic": reading["topic"][:160],
        })
    history["items"] = items[-90:]
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_PATH.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    today = datetime.now(TZ).date().isoformat()
    history = load_history()
    content = generate_content(today, history)
    save_content(content)
    build_site()
    save_history(history, content)
    print(f"Generated all three Morning Mind Lab readings for {today}.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
