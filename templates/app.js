const TOPIC_LABELS = ["FITNESS & FOOD", "PROCRASTINATION", "ATTENTION"];
const SECTION_LABELS = [
  "01 / I'M A KIND OF PERSON...",
  "02 / WHAT HAPPENS IF I DON'T CHANGE?",
  "03 / WHAT HAPPENS WHEN I CHANGE?",
  "04 / STATEMENTS TO SAY TO MYSELF",
  "05 / MY ANTI-QUITTING RULES"
];

function make(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function addParagraphs(parent, paragraphs) {
  for (const paragraph of paragraphs || []) parent.append(make("p", "", paragraph));
}

function addKeyStatement(parent, statement) {
  if (statement) parent.append(make("div", "key-statement", statement));
}

function buildReading(reading, index) {
  const card = make("article", "reading-card");
  card.id = `reading-${index}`;

  const head = make("header", "reading-head");
  head.append(make("div", "reading-number", `READING ${String(index + 1).padStart(2, "0")}  /  ${TOPIC_LABELS[index] || "DAILY READING"}`));
  head.append(make("h2", "reading-title", reading.topic));
  head.append(make("p", "reading-subtitle", reading.subtitle));
  card.append(head);

  const body = make("div", "reading-body");
  const sections = [
    { label: SECTION_LABELS[0], data: reading.identity },
    { label: SECTION_LABELS[1], data: reading.consequences },
    { label: SECTION_LABELS[2], data: reading.benefits }
  ];
  for (const section of sections) {
    const block = make("section", "section");
    block.append(make("h3", "section-kicker", section.label));
    addParagraphs(block, section.data.paragraphs);
    addKeyStatement(block, section.data.key_statement);
    body.append(block);
  }

  const identity = make("section", "section");
  identity.append(make("h3", "section-kicker", SECTION_LABELS[3]));
  const list = make("ol", "identity-list");
  for (const statement of reading.identity_statements || []) list.append(make("li", "", statement));
  identity.append(list);
  body.append(identity);

  const rules = make("section", "section");
  rules.append(make("h3", "section-kicker", SECTION_LABELS[4]));
  const ruleList = make("div", "rule-list");
  for (const item of reading.if_then_rules || []) {
    const rule = make("div", "rule");
    const line = make("p", "rule-line");
    const trigger = make("strong", "", `IF ${item.trigger},`);
    line.append(trigger, document.createTextNode(` THEN ${item.action}`));
    rule.append(line);
    if (item.explanation) rule.append(make("p", "rule-explanation", item.explanation));
    ruleList.append(rule);
  }
  rules.append(ruleList);
  body.append(rules);

  const mission = make("section", "mission");
  mission.append(make("p", "mission-label", "TODAY'S MISSION"));
  mission.append(make("p", "", reading.todays_mission));
  body.append(mission);

  card.append(body);
  return card;
}

async function loadEdition() {
  const container = document.getElementById("readings");
  try {
    const response = await fetch("./today.json", { cache: "no-store" });
    if (!response.ok) throw new Error(`Could not load today's edition (${response.status}).`);
    const edition = await response.json();
    if (!Array.isArray(edition.readings) || edition.readings.length !== 3) {
      throw new Error("Today's edition does not contain all three readings.");
    }
    container.replaceChildren(...edition.readings.map(buildReading));
    const date = new Date(`${edition.date}T00:00:00+05:30`);
    const formatted = Number.isNaN(date.getTime()) ? edition.date : date.toLocaleDateString("en-IN", {
      weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "Asia/Kolkata"
    }).toUpperCase();
    document.getElementById("edition-date").textContent = formatted;
    document.getElementById("footer-date").textContent = edition.date || "";
    document.title = `${edition.edition_title || "Morning Mind Lab"} | Morning Mind Lab`;
  } catch (error) {
    container.replaceChildren(make("div", "error-state", `${error.message} Please try refreshing the page.`));
  }
}

loadEdition();
