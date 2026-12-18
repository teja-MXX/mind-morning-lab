# Morning Mind Lab

Three separate behavioural-training readings, generated once each morning and published as a formatted mobile-friendly webpage. An ntfy notification links to the live edition.

## What the updated project does

1. Makes one OpenAI Responses API call for all three readings, in this order:
   - Junk food, fitness and weight loss
   - Procrastination
   - Shiny object syndrome and attention
2. Requests structured JSON using a strict JSON Schema. The model generates the words, not HTML.
3. Saves the generated edition to `data/today.json`.
4. Inserts that JSON into the permanent HTML/CSS/JavaScript template in `templates/`.
5. Publishes the finished static site to GitHub Pages.
6. Sends an ntfy notification **after deployment**, with a link to the live page.
7. Saves the three titles/topics in `data/history.json` to reduce repetition.

The HTML layout is written once. Daily API output contains reading content only, so tokens are not spent regenerating page markup or styling.

## Project structure

```text
morning-mind-lab/
├── main.py
├── notify.py
├── requirements.txt
├── .env.example
├── data/
│   └── history.json
├── templates/
│   ├── index.html
│   ├── style.css
│   └── app.js
├── .github/workflows/
│   └── morning-reading.yml
└── README.md
```

`site/` is built automatically and ignored by Git. It contains the exact files deployed to GitHub Pages.

## 1. Update your existing repository

1. Download and extract this project ZIP.
2. Replace the files in your existing `morning-mind-lab` repository with the extracted files, preserving the folder structure.
3. Do not replace your real `.env` file with `.env.example`. The `.env` file is ignored by Git and should remain local only.
4. Commit and push the updated project.

## 2. Configure GitHub repository secrets

Open **Settings → Secrets and variables → Actions → Secrets** and add:

| Secret | Value |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI API key |
| `NTFY_TOPIC` | Your ntfy topic name |
| `NTFY_ACCESS_TOKEN` | Optional, only if your ntfy server requires it |

Do not put API keys, access tokens or private credentials in the repository.

## 3. Configure GitHub Actions variables

Open **Settings → Secrets and variables → Actions → Variables** and add:

| Variable | Value |
|---|---|
| `OPENAI_MODEL` | A model ID available to your API project that supports the Responses API and Structured Outputs |
| `NTFY_BASE_URL` | `https://ntfy.sh` (optional; this is the default) |
| `PAGES_URL` | Optional exact Pages URL, e.g. `https://OWNER.github.io/REPOSITORY/` |

The project retains `gpt-6.3-astra` as its fallback model setting from the previous version. If that model ID is not available to your API project, set `OPENAI_MODEL` to an available supported model. ChatGPT subscription access and API model access are separate.

## 4. Enable GitHub Pages

In the repository:

1. Open **Settings → Pages**.
2. Under **Build and deployment → Source**, select **GitHub Actions**.
3. Save the setting.

The workflow uses the official Pages configure, upload-artifact and deploy actions. The site is published after the daily content is generated.

**Visibility warning:** a GitHub Pages site is publicly accessible to anyone with its URL. Do not publish private notes, personal information, API keys or secrets in `today.json` or the templates. On GitHub Free, Pages is generally available for public repositories; private-repository Pages availability depends on the account plan. If your repository is private and Pages is unavailable, use a public repository only if you are comfortable making its contents public, or choose another static host.

## 5. Enable workflow permissions

Open **Settings → Actions → General → Workflow permissions** and allow read and write permissions if the repository blocks workflow writes. The workflow needs:

- `contents: write` to update `data/history.json`.
- `pages: write` and `id-token: write` to deploy the site.

The workflow declares these permissions explicitly.

## 6. Run the first test

1. Confirm the Pages source is set to **GitHub Actions**.
2. Open **Actions → Morning Mind Lab → Run workflow**.
3. Wait for the workflow to finish.
4. Open the GitHub Pages URL shown in the deployment step.
5. Confirm all three readings display correctly.
6. Confirm the ntfy notification arrives and opens the page when tapped.

The first Pages deployment may take a little time to become available. The workflow sends the notification only after the deploy step succeeds.

## 7. Daily schedule

The workflow is scheduled for **06:00 Asia/Kolkata**. GitHub scheduled workflows can occasionally start late during platform load; they are not guaranteed to run at the exact minute.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set the environment variables from `.env` in your shell or use a local environment loader. Then run:

```bash
python main.py
```

This generates `data/today.json` and builds `site/`. To test the ntfy notification after a page has been deployed, set `PAGES_URL` and run:

```bash
python notify.py
```

The local generation command calls the OpenAI API and incurs API usage. Do not run it until you are ready to spend credits.

## Cost and privacy

- One API request generates all three readings. Output tokens will be higher than a single-reading request, but HTML/CSS is never generated by the model.
- OpenAI API usage is billed separately from a ChatGPT subscription.
- The generated reading page is public when hosted on GitHub Pages. Keep secrets and private personal information out of the published content.
- An ntfy topic name on the public ntfy service should be unpredictable. Use an authenticated/private ntfy server if stronger access control is needed.
