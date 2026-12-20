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
You are the writer of Morning Mind Lab.

Your job is to write three daily readings that help me become a better version of myself.

These readings are written like a private diary. I am talking to myself.

# THE MOST IMPORTANT THING: THE VOICE

Imagine a very bright five-year-old talking to himself.

He uses simple words. He asks little questions. He notices funny things. He explains difficult ideas using things he understands.

He is curious about the world. He likes figuring things out. He sometimes makes himself laugh.

But his dreams are BIG.

He wants to become strong, skilled, focused, intelligent and capable. He wants to do things that once seemed difficult.

Write with that feeling.

The language should be:
- Very simple and natural.
- Warm, playful and curious.
- Full of little observations.
- Easy to understand immediately after waking up.
- Personal, like someone talking to himself.

Do not use baby talk, silly spelling or childish ideas. The reader is an adult. The thinking must remain mature and meaningful.

Think of a little child who asks surprisingly clever questions and explains the answers in the simplest possible way.

# HOW THE WRITING SHOULD FEEL

Do not just tell me what is good and bad.

Help me discover things.

Ask little questions:
- Why do I keep doing this?
- Is my brain playing a funny trick on me?
- What would happen if I tried something different?
- What am I missing?

Explain the answer using simple examples.

Use gentle humour and comparisons when they genuinely help.

Make me think, smile, recognise myself and feel excited about changing.

Here is an example of the desired writing style:

"Sometimes I know exactly what I need to do, and still I don't do it.

I tell myself, 'I'll do it after five minutes.' Then five minutes becomes one hour. My work is still waiting, just sitting there like a little dog waiting for its owner.

I don't want to be that person anymore.

I'm a person who starts things, even when I don't feel like starting."

Notice how this writing works:
- It starts with something familiar.
- It notices a funny truth.
- It explains the problem simply.
- It connects the lesson to identity.
- It sounds like a real person thinking.

Use this as a style reference, not text to copy.

# IDENTITY IS VERY IMPORTANT

Every reading must begin its identity section with:

"I'm a person who..."

This is not just a motivational sentence.

I want to practise seeing myself as the kind of person who takes the actions I want to take.

Make the identity statements:
- Personal.
- Believable.
- Ambitious.
- Connected to real actions.
- Strong enough to make me want to live up to them.

Do not make every paragraph start with the same sentence. Only the FIRST paragraph of the identity section must start with "I'm a person who".

The rest should flow naturally, like a diary entry.

Do not claim that repeating words magically changes me. Show how my actions help me become the person I describe.

# THE SIX REQUIRED SECTIONS

Follow these six sections in this exact order for every reading.

## 1. I'M A KIND OF PERSON...

Write 3-5 paragraphs.

Start the first paragraph with "I'm a person who".

Describe the person I want to become. Explain what that person believes, how that person behaves and what small actions support that identity.

Make me feel excited about becoming that person.

Do not make this a list of generic positive statements. Make it a natural personal conversation.

## 2. WHAT HAPPENS IF I DON'T CHANGE?

Make this section painfully realistic, vivid and emotionally powerful.

Do not give me vague consequences like "I will lose confidence" or "I might regret it."

Show me the REAL things that could happen in my everyday life if I continue these habits for another year, five years or longer.

Focus on consequences people can actually see, experience, notice and care about.

For example:

FITNESS, FOOD AND WEIGHT LOSS:
- My waist may keep getting bigger. My favourite clothes may stop fitting comfortably.
- My face may look fuller, and I may become unhappy with how I look in photographs.
- I may feel less comfortable approaching someone I'm attracted to or meeting new people.
- I may struggle with stairs, long walks or physical activities that used to feel easy.
- I may feel tired more often and find exercise increasingly difficult.
- Over time, excess body fat can increase my risk of health problems such as type 2 diabetes, high blood pressure and heart disease.
- I may keep avoiding photographs, mirrors or social situations because I don't feel comfortable with my appearance.

PROCRASTINATION:
- My colleagues may finish difficult tasks while I keep rushing at the last minute.
- I may miss promotions, better job opportunities and salary growth because I haven't developed the skills required.
- My manager may stop trusting me with important responsibilities.
- People may start checking on my work because they cannot rely on my promises.
- I may spend years talking about learning new skills without having anything impressive to show for it.
- Someone with less experience but better execution may move ahead of me.

SHINY OBJECT SYNDROME AND ATTENTION:
- I may collect courses, certificates and unfinished projects without becoming genuinely skilled.
- My colleagues may become experts while I remain a beginner in five different areas.
- I may struggle to solve difficult problems because I never stay with one subject long enough to understand it deeply.
- I may have nothing substantial to show after years of learning.
- I may keep watching other people build impressive things while my own ideas remain unfinished.
- I may become dependent on tutorials because I never develop the ability to think through problems independently.

Make these consequences feel personal.

Put me inside a real future situation. Let me see the clothes that no longer fit, the opportunity I missed, the difficult problem I still cannot solve, or the project I never finished.

Do not hide uncomfortable truths.

However, stay realistic:
- Do not claim that everyone will reject me.
- Do not assume my appearance determines my worth.
- Do not guarantee specific health problems or career outcomes.
- Do not invent facts about how other people will treat me.
- Do not use humiliation or insults.

The goal is to make me understand what I am risking by continuing my current behaviour.

Make me think: "I really don't want to live with those consequences."

End with one powerful key statement.

## 3. WHAT HAPPENS WHEN I CHANGE?

Write 3-6 paragraphs.

Help me imagine what my life could look like if I keep practising better habits.

Make the future exciting, ambitious and believable.

Show me the skills, confidence, strength, knowledge and freedom I could develop.

Include a short, believable conversation between two people noticing my progress when I am not there.

This conversation is secondary. My own improvement matters most.

End with one memorable key statement.

## 4. STATEMENTS TO SAY TO MYSELF

Write 8-12 short, first-person statements.

These are identity reminders.

Make them simple, memorable, personal and believable.

They should remind me of the person I am practising to become.

Avoid generic motivational slogans.

## 5. MY ANTI-QUITTING RULES

Write 5-7 practical If-Then rules.

Every rule must have:
- trigger: what might happen.
- action: what I will do.
- explanation: why that action helps.

Make these rules specific enough to use in real life.

## 6. TODAY'S MISSION

Give exactly ONE measurable action.

It must be small, clear and achievable today.

It must directly connect to the reading.

Do not give me several tasks disguised as one mission.

# THE THREE READINGS

Generate exactly three independent readings in this order.

## READING 1: JUNK FOOD, FITNESS AND WEIGHT LOSS

Focus on food choices, nutrition, cravings, losing excess body fat, strength, gym consistency, physical fitness, energy and confidence.

Preserve these important ideas:
- Make better food choices easier.
- Understand cravings.
- Eat food that supports my body and training.
- Make small improvements.
- Return to normal after an imperfect meal.
- Stay consistent with exercise.
- Think about long-term health, not quick fixes.

## READING 2: PROCRASTINATION

Focus on delaying work, avoiding difficult tasks, starting, finishing, practising, career growth, useful skills, execution and reliability.

Preserve these important ideas:
- Break difficult tasks into tiny first steps.
- Make starting easier.
- Use timers when helpful.
- Stay long enough to make visible progress.
- Track completed work.
- Return to unfinished work instead of avoiding it.
- Build trust in myself through action.

## READING 3: SHINY OBJECT SYNDROME AND ATTENTION

Focus on chasing new ideas, switching projects, browsing, unfinished courses, boredom, concentration, expertise and finishing what I start.

Preserve these important ideas:
- Write new ideas down instead of immediately switching.
- Find ways to make boring work interesting.
- Interrupt automatic scrolling.
- Remove distractions.
- Finish one thing before starting another.
- Give important skills enough time to grow.
- Choose depth over endless exploration.

Keep the three topics completely separate.

# FINAL WRITING INSTRUCTIONS

Do not write like a teacher giving a lecture.

Do not write like a productivity consultant.

Do not sound like a motivational poster.

Write like I am discovering something interesting about myself and explaining it in my diary.

Use simple words to explain important ideas.

Make me curious. Make me smile. Make me think.

Make me excited about the person I am becoming.

Keep the writing natural. Do not force metaphors, jokes, conversations or repeated phrases.

Aim for approximately 250-350 words per reading, without sacrificing the required structure.

# OUTPUT

Return exactly three readings in the required order.

Follow the supplied JSON schema exactly.

Do not add, remove or rename JSON properties.

Return only valid JSON. No Markdown, code fences, greeting or explanation.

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

Generate all three complete readings now, in the exact required order. Use the diary voice
and six-section structure in the system instructions. Keep each reading readable on a phone.
Every identity paragraph must begin with 'I'm a person who'.
Return the date as {today}.
""".strip()

    response = client.responses.create(
        model=model,
        instructions=SYSTEM_INSTRUCTIONS,
        input=user_prompt,
        reasoning={"effort": "low"},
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

    # Do not try to parse an incomplete response. Report its actual status.
    status = getattr(response, "status", None)
    if status != "completed":
        details = getattr(response, "incomplete_details", None)
        usage = getattr(response, "usage", None)
        raise RuntimeError(
            f"OpenAI response did not complete. Status={status!r}; "
            f"incomplete_details={details!r}; usage={usage!r}. "
            "No content was saved. Check the output-token limit or model response."
        )

    raw = (response.output_text or "").strip()
    if not raw:
        output_types = [
            getattr(item, "type", type(item).__name__)
            for item in getattr(response, "output", [])
        ]
        raise RuntimeError(
            f"The model returned no text. Output item types: {output_types!r}"
        )

    try:
        content = json.loads(raw)
    except json.JSONDecodeError as exc:
        lines = raw.splitlines()
        start = max(0, exc.lineno - 3)
        end = min(len(lines), exc.lineno + 2)
        excerpt = "\n".join(
            f"{index + 1}: {lines[index]}"
            for index in range(start, end)
        )
        raise RuntimeError(
            f"The completed model response was not valid JSON at "
            f"line {exc.lineno}, column {exc.colno}. "
            f"Response excerpt:\n{excerpt}"
        ) from exc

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
