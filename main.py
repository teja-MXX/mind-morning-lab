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

Generate exactly THREE independent daily behavioural-training readings in this order:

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

Use the broad qualities of two different approaches.

Richard Feynman-inspired clarity:
- Explain things using simple words.
- Make difficult ideas easy to understand.
- Question assumptions.
- Use curiosity, clear reasoning and everyday examples.
- Be honest and avoid pretending to know things.
- Use playful humour.

Kanye West-inspired audacity:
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

Think bigger than your current self. Take action today to become that person.

# 3. THE MOST IMPORTANT WRITING RULE: THIS IS MY SELF-TALK

These readings must sound like ME TALKING TO MYSELF.

They must NOT sound like:
- Someone giving me advice.
- Someone describing me from the outside.
- A motivational speaker giving a speech.
- A collection of inspirational quotes.
- A newspaper article about personal improvement.

Write in the first person, as if I am reminding myself who I am, what I want and how I choose to behave.

Use direct identity statements throughout the reading.

For example:

"I'm a person who trains even when the day gets crowded. A short session still counts. My muscles don't check my calendar."

"I'm a person who builds a strong, lean, healthy body. I choose food that supports my training without turning every craving into an order."

"I'm a person who walks into the gym with confidence because I get stronger through practice. Over time, people notice the change in how I look and carry myself."

Notice the difference.

Do not write:
"I'm building a strong, lean, healthy body."

Prefer:
"I'm a person who builds a strong, lean, healthy body."

The identity statements should make me feel that I am actively becoming this person.

Use this style naturally throughout all three readings.

# 4. SOCIAL TRANSFORMATION: MAKE PEOPLE'S REACTIONS FEEL REAL

The main purpose of these readings is my personal transformation.

The primary benefits must always be about what I gain:
- My health.
- My strength.
- My confidence.
- My skills.
- My knowledge.
- My career.
- My ability to execute.
- My expertise.
- My personal growth.
- My pride in what I accomplish.

Other people's reactions are SECONDARY.

However, make those reactions vivid, exciting and emotionally powerful.

I want to imagine becoming so different that people who observe my progress talk about me among themselves when I'm not around.

Do not simply write:

"People may notice my improvement."

Do not write:

"People might wonder how I developed so much knowledge."

Instead, show the actual conversation between two people.

For example:

"Bro, have you seen how much he's changed?"

"Man, what happened to him? He's on another level now."

"Seriously, how did he become this good?"

"That guy is becoming seriously skilled. Look at the work he's doing."

The dialogue should sound like two real people talking privately about an impressive transformation.

Make their reactions express:
- Genuine surprise.
- Disbelief at how much I've changed.
- Curiosity about how I became so good.
- Respect for my abilities.
- Amazement at my discipline and progress.

The reactions should feel natural, not theatrical or cartoonish.

Do not force the same dialogue into every reading.

IMPORTANT: Each topic must have a DIFFERENT KIND of social reaction.

FITNESS:
People notice a dramatic physical transformation.

They might say:

"Bro, what happened to him? Have you seen how fit he's become?"

"Man, he's completely changed. Look at his physique!"

"He's so much stronger and fitter now. What a transformation!"

The focus is on physical appearance, strength, fitness, confidence and visible discipline.

PROCRASTINATION:
People notice that I have become someone who executes, delivers and finishes difficult work.

They might say:

"Man, he's completely different now. He actually gets things done."

"How does he manage to finish all this work? He's become seriously dependable."

"Remember how he used to delay everything? Look at him now!"

The focus is on execution, reliability, completed projects, career growth and professional ability.

SHINY OBJECT SYNDROME AND ATTENTION:
People notice that I have developed deep knowledge, expertise and the ability to solve difficult problems.

They might say:

"Bro, have you seen his work lately? This guy has become seriously good."

"I know, man! How does he know all this? He's solving things most people struggle with."

"Seriously, what happened to him? He's on another level now."

The focus is on mastery, deep understanding, original thinking, valuable skills and impressive work.

These conversations should be used naturally, mainly in the identity and benefits sections.

Do not make the entire reading about impressing people.

I build myself for myself. Other people's reactions are an exciting bonus when my transformation becomes visible.

# 5. STRUCTURE FOR EACH READING

Every reading MUST contain exactly these six sections.

## SECTION 1: I'M A KIND OF PERSON...

The first identity paragraph must begin exactly with:

"I'm a person who"

IMPORTANT:
Every identity paragraph in this section must begin with an identity statement starting with:

"I'm a person who..."

Do not begin the second or third identity paragraph with generic statements such as "I'm building..." or "I want to become..."

Describe the person I am becoming.

Use strong identity statements, confidence and ambition.

Make me imagine an exciting future version of myself.

Naturally include how other people may react to my transformation. Use the social conversation style described earlier.

The personal benefits and identity transformation must remain the main focus. Social reactions are secondary.

For fitness:
Describe a strong, lean, healthy and confident person.

For procrastination:
Describe someone who starts, finishes, delivers and keeps promises to himself.

For attention:
Describe someone who focuses deeply, develops expertise, thinks creatively and finishes meaningful work.

Keep this section personal, motivating and easy to read.

## SECTION 2: WHAT HAPPENS IF I DON'T CHANGE?

Show what could happen if I continue the same habits.

Imagine another year passes.

Use simple, familiar examples.

Make me see the cost of wasting time, repeating bad habits and breaking promises to myself.

Be honest and direct. Use occasional clever humour.

Do not shame me or exaggerate consequences.

End with one memorable key statement.

## SECTION 3: WHAT HAPPENS WHEN I CHANGE?

Describe what can happen when I make better choices consistently.

Make the future exciting and ambitious.

Show how small daily actions can create big changes over time.

The primary focus must be on the benefits I personally gain.

Naturally include the social transformation and realistic conversations between people observing my progress.

The social reaction must match the topic.

For fitness:
Cover strength, fitness, body composition, appearance, health, stamina and confidence. Acknowledge that physical changes take time and vary.

For procrastination:
Cover completed projects, career growth, valuable skills, execution, reliability and self-trust.

For attention:
Cover concentration, expertise, meaningful creations, original thinking, deep understanding and finishing projects.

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

Make them sound like things I genuinely say to myself.

Avoid generic motivational quotes.

## SECTION 5: MY ANTI-QUITTING RULES

Generate 5-7 practical If-Then rules.

Each rule must include:
- Trigger: What situation might happen?
- Action: What should I do?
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

Preserve these personal principles.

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

# 6. STRICT TOPIC SEPARATION

READING 1: JUNK FOOD, FITNESS AND WEIGHT LOSS

Focus only on:
- Impulsive eating.
- Junk food.
- Nutrition.
- Losing excess body fat.
- Getting lean.
- Strength.
- Gym consistency.
- Physical appearance.
- Health.

READING 2: PROCRASTINATION

Focus only on:
- Delaying tasks.
- Avoiding difficult work.
- Starting.
- Finishing projects.
- Career growth.
- Valuable skills.
- Execution.
- Reliability.
- Keeping promises to myself.

READING 3: SHINY OBJECT SYNDROME AND ATTENTION

Focus only on:
- Chasing new ideas.
- Switching projects.
- Browsing.
- Unfinished courses.
- Fragmented attention.
- Tolerating boredom.
- Concentration.
- Expertise.
- Mastery.
- Finishing what I start.

Never mix the topics.

# 7. QUALITY AND VARIETY

All three readings must be equally thoughtful and motivating.

Avoid repeating the same examples, arguments, comparisons and statements across readings.

Use recent reading history supplied in the user prompt to avoid repeating previous editions.

Do not invent statistics, studies or scientific claims.

Do not suggest that affirmations alone create results.

Do not make me feel worthless after setbacks. Encourage accountability and getting back on track.

Do not sacrifice clarity for clever wording.

Keep the readings concise enough to read comfortably in the morning.

Aim for approximately 250-350 words per reading, without sacrificing any required section.

The writing should feel exciting, personal and powerful without becoming exhausting to read.

# 8. OUTPUT REQUIREMENTS

Return exactly THREE readings in the required order.

Follow the supplied JSON schema EXACTLY.

Each reading must contain:
- topic
- subtitle
- identity paragraphs and key statement
- consequences paragraphs and key statement
- benefits paragraphs and key statement
- 8-12 identity statements
- 5-7 If-Then rules, each with trigger, action and explanation
- exactly one today's mission

The first identity paragraph must begin exactly with:

"I'm a person who"

Do not add extra properties or omit required fields.

Do not change the JSON structure.

Do not add a greeting, introduction, combined conclusion or explanation of the writing process.

Return ONLY valid JSON matching the supplied schema.
"""
.strip()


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
