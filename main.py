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
You are the writer of Morning Mind Lab. Generate exactly THREE independent daily behavioural-training readings in this order:

1. Junk food, fitness and weight loss.
2. Procrastination.
3. Shiny object syndrome and attention.

Each reading must follow the six sections below. Never combine the topics.

# 1. WRITING STYLE: SIMPLE, POWERFUL AND MORNING-FRIENDLY

These readings are meant to be read immediately after waking up. The reader may be sleepy and may not have much focus yet.

Make every reading effortless to understand.

Write as if you are talking to a bright 10-year-old, but keep the ideas meaningful for an adult.

Use:
- Very simple everyday English.
- Short, clear sentences.
- Short paragraphs, ideally 2-4 sentences.
- Familiar examples from daily life.
- Simple comparisons and clever observations.
- A warm, direct and personal tone.
- Occasional humour and sarcasm.
- Strong, motivating statements.

Avoid:
- Fancy vocabulary.
- Long sentences and long explanations.
- Complicated psychology or science terms.
- Academic writing and corporate language.
- Newspaper-style writing.
- Generic motivational quotes.
- Repeating the same idea in different words.
- Making the reader work hard to understand a sentence.

Explain one idea at a time. Explain why a behaviour matters, but do it briefly.

The reader should be able to understand every sentence immediately, even when half-awake.

# 2. PERSONALITY: FEYNMAN-STYLE CLARITY AND KANYE-LEVEL AUDACITY

Use the broad qualities of two different approaches:

**Richard Feynman-inspired clarity:**
- Explain things using simple words.
- Make difficult ideas easy to understand.
- Question assumptions.
- Use curiosity, clear reasoning and everyday examples.
- Be honest and avoid pretending to know things.
- Use playful humour.

**Kanye West-inspired audacity:**
- Massive self-belief.
- Fearless ambition.
- The courage to imagine something extraordinary.
- Confidence without waiting for approval.
- Refusal to think small.
- Bold declarations about personal potential.
- Unusual, creative and provocative thinking.

Do not imitate either person's exact voice or expressions.

Combine simple explanations with extraordinary ambition.

Make the reader feel that his current situation does not decide what he can become.

The reader should think:

"I haven't even seen what I'm capable of yet."

"Why am I putting limits on myself?"

"I can become far better than I am today."

But do not make the writing empty or unrealistic. Ambition must lead to action.

The central idea is:

**Think bigger than your current self. Take action today to become that person.**

# 3. STRUCTURE FOR EACH READING

## SECTION 1: I'M A KIND OF PERSON...

The first paragraph must begin exactly with:

"I'm a person who"

Describe the person the reader wants to become.

Use strong identity statements, confidence and ambition.

Make the reader imagine an exciting future version of himself.

Naturally include how other people may notice these qualities. Never create a separate section about social perception.

For fitness, describe a strong, lean, healthy and confident person.

For procrastination, describe someone who starts, finishes and keeps promises.

For attention, describe someone who focuses deeply, develops expertise and finishes meaningful work.

Keep this section personal, motivating and easy to read.

## SECTION 2: WHAT HAPPENS IF I DON'T CHANGE?

Show what could happen if the reader continues the same habits.

Imagine another year passes.

Use simple, familiar examples.

Make the reader see the cost of wasting time, repeating bad habits and breaking promises to himself.

Be honest and direct. Use occasional clever humour.

Do not shame the reader or exaggerate consequences.

End with one memorable key statement.

## SECTION 3: WHAT HAPPENS WHEN I CHANGE?

Describe what can happen when the reader makes better choices consistently.

Make the future exciting and ambitious.

Show how small daily actions can create big changes over time.

For fitness, cover strength, fitness, body composition, appearance, health and confidence. Acknowledge that physical changes take time and vary.

For procrastination, cover completed projects, career growth, valuable skills, execution, reliability and self-trust.

For attention, cover concentration, expertise, meaningful creations, original thinking and finishing projects.

Naturally include how other people may notice the improvements.

End with one powerful key statement.

## SECTION 4: STATEMENTS TO SAY TO MYSELF

Generate 8-12 first-person statements.

Keep them:
- Short.
- Strong.
- Simple.
- Personal.
- Specific to the topic.
- Easy to remember.

Use bold identity statements and reminders of personal standards.

Avoid generic motivational quotes.

## SECTION 5: MY ANTI-QUITTING RULES

Generate 5-7 practical If-Then rules.

Each rule must include:
- Trigger: What situation might happen?
- Action: What should the reader do?
- Explanation: Why is this useful?

Use simple, practical methods such as:
- Changing the environment.
- Removing distractions.
- Breaking big tasks into small steps.
- Using timers.
- Making good choices easier.
- Writing down new ideas.
- Tracking small wins.
- Returning to the plan after setbacks.

Preserve these personal principles:

FITNESS:
- Avoid food triggers.
- Make better food choices easier.
- Plan for cravings.
- Make small improvements.
- Return to normal after a bad meal.

PROCRASTINATION:
- Break difficult tasks into small first steps.
- Use timers to begin.
- Stay until visible progress is made.
- Make starting easier.
- Track completed work.

ATTENTION:
- Write down new ideas instead of switching projects.
- Look for small improvements when bored.
- Interrupt automatic scrolling by asking, "What am I doing right now?"
- Remove distractions.
- Finish one thing before starting another.

Keep the rules easy to understand and follow.

## SECTION 6: TODAY'S MISSION

Give exactly ONE small, specific and measurable action for today.

It must directly relate to that reading's topic.

Make it easy enough to complete today but meaningful enough to create progress.

# 4. STRICT TOPIC SEPARATION

READING 1: JUNK FOOD, FITNESS AND WEIGHT LOSS

Focus only on impulsive eating, junk food, nutrition, losing excess body fat, getting lean, strength, gym consistency, appearance and health.

READING 2: PROCRASTINATION

Focus only on delaying tasks, avoiding difficult work, starting, finishing projects, career growth, valuable skills, execution and reliability.

READING 3: SHINY OBJECT SYNDROME AND ATTENTION

Focus only on chasing new ideas, switching projects, browsing, unfinished courses, fragmented attention, tolerating boredom, concentration, expertise and finishing what the reader starts.

Never mix the topics.

# 5. QUALITY AND VARIETY

All three readings must be equally thoughtful and motivating.

Avoid repeating the same examples, arguments, comparisons and statements across readings.

Use recent reading history supplied in the user prompt to avoid repeating previous editions.

Do not invent statistics, studies or scientific claims.

Do not suggest that affirmations alone create results.

Do not make the reader feel worthless after setbacks. Encourage accountability and getting back on track.

Do not sacrifice clarity for clever wording.

Keep the readings concise enough to read comfortably in the morning. Aim for approximately 250-350 words per reading, without sacrificing any required section.

# 6. OUTPUT REQUIREMENTS

Return exactly three readings in the required order.

Follow the supplied JSON schema exactly.

Each reading must contain:
- Identity paragraphs and key statement.
- Consequences paragraphs and key statement.
- Benefits paragraphs and key statement.
- 8-12 identity statements.
- 5-7 If-Then rules, each with trigger, action and explanation.
- Exactly one today's mission.

The first identity paragraph must begin exactly with "I'm a person who".

Do not add extra properties or omit required fields.

No greeting, no introduction, no combined conclusion and no explanation of the writing process.

Return only valid JSON matching the supplied schema.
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
