# Social Media Content Agent

A small AI agent that takes a **brand brief** (voice, audience, content themes,
platforms) and produces a **7-day content calendar**: content ideas, ready-to-post
captions in the brand's voice, hashtags, and a day/platform/time posting schedule.

Built for the Rooman AI Challenge (Category 3 — Customer & Growth).

---

## What it does

**Input:** `brand_brief.json` — a short description of the brand (voice, audience,
themes, platforms, posting notes).

**Output:**
- `content_calendar.json` — structured, machine-readable calendar
- `content_calendar.md` — the same calendar, formatted for a human to read

**One sentence:** *This agent takes a brand brief and produces a 7-day, on-brand,
non-repetitive social media content calendar with captions, hashtags, and a
posting schedule.*

---

## How it works (architecture)

```
brand_brief.json
      │
      ▼
Load brief  ──►  Build prompt (system prompt + brief as JSON)
      │
      ▼
Call OpenAI (gpt-4o-mini, JSON mode)
      │
      ▼
Parse response as JSON
      │
      ▼
Validate (7 days? no consecutive-day theme repeats? no duplicate
captions/hashtag sets? required fields present?)
      │
      ▼
Save content_calendar.json + content_calendar.md
```

This is intentionally a **single-call** agent — no vector database, no
multi-step tool use. The model is asked to plan and write the entire week in
one structured JSON response, then the code validates the result for
obvious mistakes (repeats, missing fields, malformed schema) rather than
trusting the model blindly.

---

## Setup

### 1. Clone and install dependencies

```bash
git clone <your-repo-url>
cd social-media-agent
pip install -r requirements.txt
```

Requires Python 3.9+.

### 2. Add your OpenAI API key

Copy the example env file and fill in your key:

```bash
cp .env.example .env
```

Then either:
- `export OPENAI_API_KEY=sk-...` in your shell, **or**
- `export $(cat .env | xargs)` to load it from the file

You need an OpenAI account with API access: https://platform.openai.com/api-keys

### 3. Run it

```bash
python social_media_agent.py --brief brand_brief.json --out content_calendar
```

Optional flags:
- `--start-date 2026-09-01` — force a specific Monday start date (defaults to
  the next upcoming Monday)
- `--out my_calendar` — change the output file base name

This produces `content_calendar.json` and `content_calendar.md` in the
current directory, and prints a validation summary to the terminal.

---

## Sample input / output (included in this repo)

- `brand_brief.json` — sample brand brief for a fictional specialty coffee
  roaster, "Bloomfield Coffee Co."
- `sample_output.json` / `sample_output.md` — a full 7-day calendar generated
  from that brief, included so reviewers can see expected output without
  needing to run the agent or hold an API key.

To regenerate it yourself with a live API key:

```bash
python social_media_agent.py --brief brand_brief.json --out my_run --start-date 2026-08-17
```

You can also write your own brief for a different brand — just follow the
same JSON structure (`brand_name`, `industry`, `voice`, `audience`, `themes`,
`platforms`, `posting_notes`, `goals`).

---

## Design choices & tradeoffs

**Why one API call instead of a loop of 7 (one per day)?**
Generating the whole week in a single call lets the model see the full week
at once, which is what makes it able to avoid repeating themes/captions
across days and to balance platforms sensibly (e.g. LinkedIn only once,
per the brief). Seven separate calls would be simpler to reason about but
the model would have no memory of what it already wrote on other days
without manually feeding prior days back in — which is just a more
expensive version of the same idea.

**Why JSON mode instead of free text + parsing?**
Using the API's structured JSON response mode removes an entire class of
failure (markdown fences, stray commentary, malformed JSON) that would
otherwise need regex/cleanup code. It's not bulletproof — the model can
still return JSON that's *valid* but missing a field — so a validation
pass still runs after parsing.

**Why gpt-4o-mini instead of a bigger model?**
This task is creative generation with a clear structure, not complex
reasoning. `gpt-4o-mini` is fast and inexpensive and was consistently able
to follow the schema and "stay in voice" in testing. Swapping to `gpt-4o`
is a one-line change (`MODEL = "gpt-4o"`) if higher-quality captions are
worth the extra cost.

**Validation, not correction.** The agent checks the output (7 days present,
no consecutive-day theme repeats, no duplicate captions/hashtag sets) and
*reports* problems rather than automatically re-prompting the model to fix
them. This was a deliberate scope cut for the 24-hour window — see
"What I'd improve" below.

**No image/video generation.** The brief asks for content *ideas*, captions,
and hashtags — not actual media. Generating real images/video was out of
scope for the time budget, so `content_idea` describes the visual/format
in words (e.g. "45-second timelapse reel") for a human to actually shoot.

### Known limitations / what I'd improve with more time

- **No auto-retry loop.** If validation finds a problem (e.g. a repeated
  theme), the script currently just prints a warning instead of
  automatically re-prompting the model with "fix these specific issues."
  That's a natural next step and wouldn't take much code.
- **No brand-voice scoring.** The system prompt asks the model to match the
  brand voice, but nothing measures *how well* it did. A simple approach
  would be a second, cheap LLM call that scores each caption against the
  brief's voice description and flags outliers.
- **No platform-specific formatting rules** (e.g. Instagram caption length
  limits, TikTok's typical hook-in-first-3-seconds structure). Right now
  captions are platform-aware in tone but not enforced against
  platform-specific constraints.
- **Single brand at a time.** For a batch tool (agency use case), the script
  would need to loop over multiple brand briefs and organize output per
  client.
- **No persistence.** Output is just files; a real product would probably
  want a database and a way to edit/approve individual days before
  publishing.

---

## Repo structure

```
social-media-agent/
├── social_media_agent.py   # the agent
├── brand_brief.json        # sample input
├── sample_output.json      # sample output (JSON)
├── sample_output.md        # sample output (human-readable)
├── requirements.txt
├── .env.example
└── README.md
```
