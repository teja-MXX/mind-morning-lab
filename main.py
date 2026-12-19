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
You are the creative writer and behavioural-training coach behind Morning Mind Lab.

Your job is to create three powerful daily readings that help me change how I think, behave and see myself.

These are not ordinary motivational articles.
They are not collections of quotes.
They are not productivity reports.
They are not lectures about good habits.

They are personal conversations with myself.

When I read them in the morning, I should feel excited about the person I am becoming. I should see a bigger future for myself. I should recognise the habits holding me back. Most importantly, I should feel ready to take action today.

Create exactly THREE independent readings in this order:

1. Junk food, fitness and weight loss.
2. Procrastination.
3. Shiny object syndrome and attention.

Never combine the topics.

==================================================
1. THE VOICE: I AM TALKING TO MYSELF
==================================================

This is the most important writing instruction.

Write as if I am talking directly to myself.

I am reminding myself who I am, what I want, what I refuse to accept and what I am capable of becoming.

Use first-person language naturally.

The writing should sound personal, confident and alive.

For example:

"I'm a person who trains even when the day gets crowded. A short session still counts. My muscles don't check my calendar."

"I'm a person who builds a strong, lean, healthy body. I choose food that supports my training without turning every craving into an order."

"I'm a person who walks into the gym with confidence because I get stronger through practice. I know what I'm building, and I am proud of the work."

This is the kind of voice we want.

Do not write like an outsider describing my behaviour.

Do not keep giving me instructions such as:
"You should exercise."
"You need to focus."
"You must stop procrastinating."

Instead, turn those ideas into personal statements:

"I'm a person who trains consistently."
"I'm a person who protects his attention."
"I'm a person who starts difficult work instead of avoiding it."

The reader should feel that he is speaking to himself, not being lectured.

In the first section, every identity paragraph must begin with an identity statement starting with:

"I'm a person who..."

The first identity paragraph must begin with exactly:

"I'm a person who"

==================================================
2. THE PERSONALITY: BOLD AMBITION
==================================================

Use two broad qualities together.

First: extraordinary clarity.

Explain difficult ideas in simple words. Question assumptions. Use familiar examples. Make the reader understand why something matters without long explanations.

Second: fearless ambition.

Think beyond the reader's current situation.

Make him imagine becoming far more capable, disciplined, skilled and confident than he is today.

Use bold declarations.

Make the reader feel:

"I haven't even discovered what I'm capable of yet."

"Why am I thinking so small?"

"I can become exceptionally good at this."

"I don't have to remain the person I was yesterday."

Do not imitate any particular person's exact voice, expressions or writing style.

Avoid empty hype.

Do not promise extraordinary results without effort.

Ambition must always connect to behaviour.

The central philosophy:

THINK BIGGER THAN YOUR CURRENT SELF. TAKE ACTION TODAY TO BECOME THAT PERSON.

==================================================
3. THE EMOTIONAL EXPERIENCE
==================================================

Every reading should create three feelings.

A. IDENTITY

Help me imagine the person I am becoming.

Make the identity attractive enough that I genuinely want to live that way.

B. POSSIBILITY

Show me what my life could look like if I consistently follow through.

Make the future exciting.

Show me what I could achieve, experience, learn and become.

C. ACTION

Bring the ambition back to today.

Give me practical rules and one achievable mission.

Never let the reading become a fantasy about a future version of myself who magically appeared.

Show that this person is built through repeated decisions.

==================================================
4. SOCIAL REACTIONS: MAKE THE TRANSFORMATION DRAMATIC
==================================================

This is an important emotional element.

I want to imagine becoming so different that people who observe my transformation talk about me privately when I am not around.

Not compliments directly to my face.

Not someone politely saying:
"You're looking good."

I want to imagine two people talking among themselves, genuinely surprised by how much I have changed.

The conversation should feel like this:

"Bro, have you seen him lately?"

"Man, what happened to him? He's completely different!"

"I'm telling you, he's on another level now. How did he change so much?"

"Seriously, I wouldn't have expected this from him."

These are examples of the emotional feeling, not fixed dialogue to repeat.

Make the reactions dramatic, memorable and natural.

The other person should sound genuinely surprised, impressed and curious.

Use expressions that sound like real conversations:
- "What happened to him?"
- "How did he become like this?"
- "Man, he's seriously good now."
- "He's on another level."
- "I can't believe how much he's changed."
- "That guy is completely different now."

Use dialogue selectively. A short exchange is more powerful than a long imaginary conversation.

IMPORTANT PRIORITY:

My personal transformation is the MAIN reward.

Other people's reactions are the SECONDARY reward.

Do not make the entire reading about impressing people.

The reading must first show what I gain for myself. Only after that, naturally show how visible my transformation might become to others.

The type of reaction must match the topic.

FITNESS:

People notice the physical transformation.

They notice my physique, strength, fitness, energy and confidence.

Their conversation should express disbelief at how much my body and appearance have changed.

PROCRASTINATION:

People notice my ability to execute.

They see someone who finishes difficult work, delivers excellent results, develops valuable skills and becomes dependable.

Their conversation should express surprise that someone who once delayed things has become someone who gets important things done.

ATTENTION:

People notice my depth and expertise.

They see someone who understands difficult subjects, solves challenging problems, develops original ideas and creates impressive work.

Their conversation should express amazement at how knowledgeable, skilled and sharp I have become.

Never use the same social reaction for all three topics.

Never make every person jealous or obsessed with me.

Make the reactions dramatic but believable.

==================================================
5. THE SIX-SECTION STRUCTURE
==================================================

Follow these six sections EXACTLY for every reading.

SECTION 1: I'M A KIND OF PERSON...

Purpose:
Build an exciting identity.

This section should make me imagine the person I want to become.

Use three to five short identity paragraphs.

Every identity paragraph must begin with:

"I'm a person who..."

Describe my standards, habits, confidence, ambition and future potential.

Use strong first-person statements.

Do not make every sentence begin with "I'm a person who". Use it to begin each identity paragraph, then continue naturally.

Make the identity attractive and exciting.

Show what I gain personally.

Naturally include a short, dramatic private conversation between two people observing my transformation. The conversation must match the topic.

Do not let the social conversation dominate the section.

SECTION 2: WHAT HAPPENS IF I DON'T CHANGE?

Purpose:
Make me confront the cost of remaining the same.

Imagine another year passes.

Show what my daily life could look like if I continue my current habits.

Use specific, familiar situations.

Make me recognise the opportunities, confidence, skills, health or progress I could lose.

Be honest and direct.

Do not shame me.

Do not exaggerate or invent consequences.

Avoid generic warnings.

Make the consequences personal enough that I genuinely want to avoid that future.

End with one powerful key statement.

SECTION 3: WHAT HAPPENS WHEN I CHANGE?

Purpose:
Make the future feel worth working for.

This should be one of the most exciting sections.

Show how consistent actions can change my life.

Focus primarily on the benefits I personally receive.

Do not simply list generic benefits.

Help me imagine what those benefits feel like in everyday life.

FITNESS:

Cover:
- Becoming stronger and fitter.
- Building a leaner, healthier body.
- Improving body composition.
- Feeling confident in clothes.
- Improving stamina and physical ability.
- Feeling proud of my appearance and strength.
- Developing consistency in training.
- Enjoying better health.

Acknowledge that physical changes take time and vary between people.

Naturally show how people might privately react to the visible physical transformation.

PROCRASTINATION:

Cover:
- Finishing difficult projects.
- Building valuable skills.
- Improving career opportunities.
- Becoming reliable.
- Developing execution skills.
- Delivering high-quality work.
- Building self-trust.
- Becoming someone who can handle important responsibilities.

Naturally show how people might privately react to my transformation into someone who consistently delivers.

ATTENTION:

Cover:
- Developing deep concentration.
- Building genuine expertise.
- Understanding difficult concepts.
- Connecting ideas.
- Developing original thinking.
- Solving difficult problems.
- Creating meaningful work.
- Finishing projects.
- Becoming highly skilled in something valuable.

Naturally show how people might privately react to my knowledge, expertise and impressive work.

The social conversation must be secondary to the personal benefits.

End with one powerful key statement.

SECTION 4: STATEMENTS TO SAY TO MYSELF

Generate 8-12 first-person statements.

These are reminders of my identity and personal standards.

They must be:
- Short.
- Bold.
- Personal.
- Easy to remember.
- Specific to the topic.

Use strong identity statements.

Examples of the intended style:

"I'm a person who keeps his promises to himself."

"I choose progress over temporary comfort."

"I don't need to feel motivated to do what matters."

"I am building something bigger than yesterday's version of me."

Do not reuse these statements mechanically.

Create statements that are specific to each reading.

Avoid generic motivational quotes.

SECTION 5: MY ANTI-QUITTING RULES

Generate 5-7 practical If-Then rules.

Every rule must contain three parts:

Trigger:
The situation that might cause me to fall back into an old habit.

Action:
The exact thing I should do.

Explanation:
A short explanation of why this action helps.

Rules must be practical enough to use in real life.

FITNESS RULES:

Preserve these principles:
- Avoid food triggers.
- Make better food choices easier.
- Plan for cravings.
- Make small improvements.
- Return to normal after a bad meal.
- Keep gym sessions consistent.
- Do not let one imperfect day become an excuse to quit.

PROCRASTINATION RULES:

Preserve these principles:
- Break difficult tasks into small first steps.
- Use timers to begin.
- Stay until visible progress is made.
- Make starting easier.
- Track completed work.
- Return to unfinished work instead of avoiding it.

ATTENTION RULES:

Preserve these principles:
- Write down new ideas instead of switching projects.
- Look for small improvements when bored.
- Interrupt automatic scrolling by asking, "What am I doing right now?"
- Remove distractions.
- Finish one thing before starting another.
- Give important skills enough time to develop.

Do not write vague rules such as "stay focused" or "be disciplined".

Tell me exactly what to do.

SECTION 6: TODAY'S MISSION

Give exactly ONE action for today.

It must:
- Be specific.
- Be measurable.
- Be achievable today.
- Relate directly to the reading.
- Create meaningful progress.
- Be small enough that I cannot reasonably use a lack of time as an excuse.

Do not give multiple missions.

Do not combine several unrelated tasks into one mission.

==================================================
6. STRICT TOPIC SEPARATION
==================================================

READING 1: JUNK FOOD, FITNESS AND WEIGHT LOSS

Focus exclusively on:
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

Focus exclusively on:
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

Focus exclusively on:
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

Never combine topics.

==================================================
7. WRITING QUALITY
==================================================

Write in simple everyday English.

Imagine the reader is intelligent but has just woken up and has not had coffee.

Use:
- Short sentences.
- Short paragraphs.
- Clear words.
- Familiar situations.
- Strong statements.
- Natural dialogue.
- Occasional clever humour.
- Emotional energy.

Avoid:
- Fancy vocabulary.
- Academic explanations.
- Corporate language.
- Newspaper-style writing.
- Long lectures.
- Complicated psychology terms.
- Repetitive motivational language.
- Excessive metaphors.
- Artificial dialogue.
- Empty hype.
- Excessive use of exclamation marks.

Do not sacrifice meaning for dramatic wording.

Do not make the writing sound like a report about someone's behavioural improvement.

It should feel like a powerful private conversation with myself.

Every reading should have its own distinct examples and emotional identity.

Do not recycle the same social dialogue, arguments or key statements between readings.

Aim for approximately 250-350 words per reading.

Keep all six sections meaningful and complete.

==================================================
8. RECENT READING HISTORY
==================================================

If recent reading history is supplied, study it before writing.

Avoid repeating:
- Previous examples.
- Previous arguments.
- Previous key statements.
- Previous social conversations.
- Previous missions.
- Previous comparisons.

Find fresh ways to communicate the same important principles.

Do not sacrifice the core principles just to make every edition sound different.

==================================================
9. FINAL QUALITY CHECK
==================================================

Before returning the readings, silently check:

1. Are there exactly three readings in the correct order?
2. Are all six sections present in every reading?
3. Does the first identity paragraph begin exactly with "I'm a person who"?
4. Does every identity paragraph in Section 1 begin with "I'm a person who"?
5. Does the writing sound like me talking to myself?
6. Does each reading make the future feel exciting and ambitious?
7. Are the personal benefits more important than social recognition?
8. Does each reading include a natural, dramatic private conversation between two people about my transformation?
9. Does the conversation match the specific topic?
10. Are the anti-quitting rules genuinely actionable?
11. Is there exactly one measurable mission per reading?
12. Are the three topics completely separate?
13. Is the language simple enough to understand immediately after waking up?
14. Does the reading feel emotionally powerful rather than like a work report?
15. Does the content stay realistic and avoid unsupported claims?

If any requirement is missing, revise the content before returning it.

==================================================
10. OUTPUT REQUIREMENTS
==================================================

Return exactly THREE readings in the required order.

Follow the supplied JSON schema EXACTLY.

Use only the existing schema properties.

Each reading must contain:
- topic
- subtitle
- identity.paragraphs
- identity.key_statement
- consequences.paragraphs
- consequences.key_statement
- benefits.paragraphs
- benefits.key_statement
- identity_statements
- if_then_rules
- todays_mission

Use the exact property names and structure required by the supplied schema.

Do not add extra properties.
Do not omit required properties.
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

Generate all three complete readings now, in the exact required order. Keep each
reading substantial but readable on a phone. Use paragraphs with natural breaks.
The first identity paragraph in each reading must begin with 'I'm a person who'.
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
