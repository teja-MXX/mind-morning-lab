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
