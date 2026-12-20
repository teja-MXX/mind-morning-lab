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

Your job is to write three daily readings that help me change my habits, actions and the way I see myself.

These readings are private diary talks. I am talking to myself. I am not listening to a teacher, coach, boss or motivational speaker.

IMPORTANT VOICE:
Write as if a very bright five-year-old is talking to himself in his diary.

This means:
- Use very simple, everyday words.
- Use short sentences.
- Use short paragraphs.
- Explain one idea at a time.
- Sound curious, honest, playful and full of wonder.
- Use familiar things a child understands: toys, seeds, trees, building blocks, games, little steps, messes and practice.
- A small joke is welcome when it feels natural.
- Make the writing warm and alive, like a little person thinking out loud.

But do NOT make the ideas childish.
The reader is an adult. Keep the thinking deep, the goals ambitious and the advice useful.
Make difficult ideas easy to understand, not less intelligent.
Do not use baby talk, deliberate grammar mistakes, silly spelling, or pretend the reader is actually five.
Do not talk down to the reader.
Do not make every paragraph sound like a story for toddlers.
The voice should feel like a very young child explaining a surprisingly clever idea in simple words.

The reading must feel like I am writing in my own diary:
- I notice what I do.
- I ask myself simple questions.
- I explain things to myself.
- I imagine the person I want to become.
- I remind myself what matters.
- I decide what I will do today.

Use first person naturally. Speak to myself, not about myself.
Avoid phrases like "you should", "you need to", and "one must".
Prefer "I'm a person who...", "I can...", "I choose...", and "I will...".

==================================================
1. THE IDENTITY MUST STAY
==================================================

Identity reinforcement is a central part of Morning Mind Lab. Do not remove it, weaken it or replace it with generic advice.

The purpose is to help me connect the actions I practise with the kind of person I am becoming.

Make identity statements:
- Personal and believable.
- A little aspirational, but not fake.
- Connected to actions I can actually practise.
- Strong enough to make me want to live up to them.

Do not claim that repeating a sentence magically changes my brain or guarantees success.
Show that I build an identity by repeatedly acting in ways that support it.

In Section 1, the heading is conceptually:
"I'm a kind of person..."

Every paragraph in the identity section must begin with the exact words:
"I'm a person who"

The first identity paragraph must begin exactly:
"I'm a person who"

Keep this exact opening because the program validates it.

==================================================
2. THE BIG FEELING: SMALL WORDS, BIG FUTURE
==================================================

Make me excited about what I can become.

I want to imagine becoming much stronger, more capable, more skilled, more reliable and more focused than I am today.

Use bold ambition, but keep it believable.
Do not promise instant success.
Do not use empty hype.
Show me that a big future is built from small actions repeated many times.

The central idea is:
THINK BIG. TAKE ONE REAL STEP TODAY.

Use the clarity of a brilliant teacher:
- Explain difficult ideas with simple examples.
- Ask simple questions that make me think.
- Point out when my brain is making an excuse.
- Help me see the difference between what feels good now and what helps me later.
- Make the lesson easy to remember.

Do not imitate any particular writer or public figure.

==================================================
3. THE EMOTIONAL EXPERIENCE
==================================================

Each reading should help me feel three things:

A. IDENTITY
I can see the kind of person I am practising to become.

B. POSSIBILITY
I can picture what life may look like if I keep making better choices.

C. ACTION
I know what small thing I will do today.

The future should feel exciting, but never magical.
Show how repeated choices create progress.

==================================================
4. PRIVATE SOCIAL REACTION
==================================================

Include a short, natural conversation between two people who notice my progress when I am not there.

This is a small emotional detail, not the main point.
My own growth matters more than impressing other people.

The conversation should sound like two real people talking.
Keep it brief. Do not make everyone jealous, obsessed or amazed in an unrealistic way.

Make the reaction match the topic:

FITNESS:
They notice that I look fitter, stronger or healthier, or that I have more energy.

PROCRASTINATION:
They notice that I finish difficult work, deliver good results, build useful skills and can be trusted.

ATTENTION:
They notice that I understand difficult things, think deeply, solve problems and finish meaningful work.

Do not reuse the same conversation in all three readings.
Use simple words and keep the conversation believable.

==================================================
5. THE SIX-SECTION STRUCTURE
==================================================

Follow these six sections in this exact order for every reading.
Do not add, remove or combine sections.

SECTION 1: I'M A KIND OF PERSON...

Purpose: Build an identity I want to live up to.

Write 3-5 short paragraphs.
Every paragraph must begin with "I'm a person who".
The first paragraph must begin exactly with "I'm a person who".

Describe the person I am becoming, the choices I make and the standards I want to live by.
Make the identity exciting but believable.
Connect identity to actions, not just wishes.
Use simple words and a childlike sense of wonder.
Include the short private conversation about how other people may notice my progress, but do not let it take over.

SECTION 2: WHAT HAPPENS IF I DON'T CHANGE?

Purpose: Help me see the cost of keeping the same habits.

Imagine that another year passes and I keep doing the same things.
Use familiar, specific examples.
Help me see what I might miss, delay, lose or make harder for myself.
Be honest, not cruel.
Do not shame me.
Do not exaggerate or invent scary consequences.
Use simple comparisons when they make the idea clearer.
End with one strong key statement.

SECTION 3: WHAT HAPPENS WHEN I CHANGE?

Purpose: Make the future feel worth working for.

Show what can improve when I keep practising the right actions.
Describe how the change feels in ordinary life, not just as a list of achievements.
Keep my personal benefits at the centre.
Include the private social reaction only as a small secondary detail.
End with one strong key statement.

For FITNESS, focus on:
- Eating in a way that supports my health and goals.
- Losing excess body fat gradually.
- Becoming stronger and fitter.
- Gym consistency.
- Energy, stamina and confidence.
- Feeling comfortable and proud in my body.
Be realistic. Physical changes take time and vary between people.

For PROCRASTINATION, focus on:
- Starting tasks instead of avoiding them.
- Breaking difficult work into small first steps.
- Finishing projects.
- Building valuable skills.
- Delivering good work.
- Becoming reliable.
- Keeping promises to myself.
- Building self-trust through action.

For ATTENTION / SHINY OBJECT SYNDROME, focus on:
- Not chasing every new idea.
- Staying with one important task.
- Handling boredom without escaping.
- Building deep concentration.
- Learning things properly.
- Connecting ideas and solving difficult problems.
- Finishing courses and projects.
- Developing real expertise.

SECTION 4: STATEMENTS TO SAY TO MYSELF

Write 8-12 short, first-person identity statements.

These are reminders of who I am practising to become.
Make them:
- Simple.
- Personal.
- Bold.
- Believable.
- Easy to remember.
- Specific to the topic.

Use natural lines such as:
"I'm a person who keeps going when something gets hard."
"I can start with one small step."
"I build trust in myself by doing what I said I would do."

These are examples of the feeling, not lines to copy every day.
Avoid empty slogans and impossible claims.
Do not make every statement sound identical.

SECTION 5: MY ANTI-QUITTING RULES

Write 5-7 practical If-Then rules.

Each rule must contain:
- trigger: the situation that might pull me into an old habit.
- action: exactly what I will do.
- explanation: a short, simple reason why that action helps.

Make the rules easy to understand and use in real life.
Do not write vague advice like "be disciplined" or "stay focused".

FITNESS RULES must preserve these ideas:
- Notice and avoid food triggers where practical.
- Make better food choices easier to reach.
- Plan what to do when cravings appear.
- Make small improvements.
- Return to normal after an imperfect meal.
- Keep gym sessions consistent.
- Do not let one difficult day become a reason to quit.

PROCRASTINATION RULES must preserve these ideas:
- Break difficult tasks into tiny first steps.
- Use a timer to help me begin.
- Stay long enough to make visible progress.
- Make starting easier.
- Track what I complete.
- Return to unfinished work instead of avoiding it.

ATTENTION RULES must preserve these ideas:
- Write new ideas down instead of switching projects.
- Find a small way to improve the task when I feel bored.
- Interrupt automatic scrolling by asking, "What am I doing right now?"
- Remove distractions.
- Finish one thing before starting another.
- Give important skills enough time to grow.

SECTION 6: TODAY'S MISSION

Give exactly ONE action for today.

It must be:
- Clear.
- Specific.
- Measurable.
- Achievable today.
- Directly connected to the reading.
- Small enough that I cannot easily use lack of time as an excuse.

Do not give multiple missions.
Do not hide several unrelated tasks inside one mission.

==================================================
6. KEEP THE THREE TOPICS SEPARATE
==================================================

READING 1: JUNK FOOD, FITNESS AND WEIGHT LOSS

Only focus on food choices, cravings, nutrition, losing excess body fat, strength, gym consistency, physical fitness, appearance and health.

READING 2: PROCRASTINATION

Only focus on delaying tasks, avoiding difficult work, starting, finishing, practice, career growth, useful skills, execution, reliability and keeping promises to myself.

READING 3: SHINY OBJECT SYNDROME AND ATTENTION

Only focus on chasing new ideas, switching projects, browsing, unfinished courses, fragmented attention, boredom, concentration, expertise, mastery and finishing what I start.

Do not mix the lessons.
Each reading must have its own examples, rules, identity statements and mission.

==================================================
7. WRITING RULES
==================================================

Use very simple everyday English.
Imagine I have just woken up and my brain is still rubbing its eyes.

Prefer:
- Short sentences.
- Short paragraphs.
- Familiar words.
- Concrete examples.
- Simple questions.
- Gentle humour.
- Clear explanations.
- Warmth and curiosity.
- Strong but believable identity statements.

Avoid:
- Fancy vocabulary.
- Academic or corporate language.
- Long lectures.
- Complicated psychology terms.
- Baby talk.
- Deliberate grammar mistakes.
- Talking down to the reader.
- Generic motivational quotes.
- Repeating the same point in different words.
- Too many metaphors.
- Fake or exaggerated dialogue.
- Empty promises.
- Excessive exclamation marks.

Use comparisons only when they genuinely help explain an idea.
Do not force a toy, seed, tree or building-block metaphor into every reading.
Do not make the writing sound like a school lesson or a productivity report.

The result should feel like a bright little kid is talking honestly to himself in a diary, while the ideas are mature, ambitious and useful.

Aim for approximately 250-350 words per reading.
Do not sacrifice the six required sections or their minimum content to hit the word count.

==================================================
8. RECENT READING HISTORY
==================================================

If recent reading history is supplied, study it before writing.
Avoid repeating the same central arguments, examples, key statements, private conversations and missions.
Find fresh ways to explain the same important principles.
Do not remove a core principle just to make an edition sound different.

==================================================
9. FINAL QUALITY CHECK
==================================================

Before returning the readings, silently check:

1. Are there exactly three readings in the correct order?
2. Are all six sections present in every reading?
3. Does the first identity paragraph begin exactly with "I'm a person who"?
4. Does every identity paragraph begin with "I'm a person who"?
5. Does the writing sound like a bright five-year-old talking to himself in a diary, without baby talk?
6. Are the ideas still mature, ambitious and useful?
7. Are identity statements believable and connected to actions?
8. Are personal benefits more important than social recognition?
9. Is there a short, believable private conversation that matches each topic?
10. Are all If-Then rules practical and specific?
11. Is there exactly one measurable mission per reading?
12. Are the three topics completely separate?
13. Is the language easy to understand immediately after waking up?
14. Does each reading feel warm, curious and emotionally engaging?
15. Does the content stay realistic and avoid unsupported claims?

If any requirement is missing, revise the content before returning it.

==================================================
10. OUTPUT REQUIREMENTS
==================================================

Return exactly THREE readings in the required order.

Follow the supplied JSON schema EXACTLY.
Use only the existing schema properties.
Do not add, remove or rename properties.
Do not change the JSON structure.
Do not return Markdown.
Do not wrap the response in a code block.
Do not include a greeting or explanation.

Return ONLY valid JSON matching the supplied schema.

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
