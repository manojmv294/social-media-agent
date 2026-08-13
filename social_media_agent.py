#!/usr/bin/env python3
"""
Social Media Content Agent
---------------------------
Takes a brand brief (voice, audience, themes) and generates a 7-day
content calendar: post ideas, captions, hashtags, and a posting schedule
(day / platform / time).

Usage:
    python social_media_agent.py --brief brand_brief.json --out content_calendar

Requires:
    OPENAI_API_KEY environment variable set.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta

from openai import OpenAI

MODEL = "gpt-4o-mini"  # fast + cheap, good enough for structured generation

SYSTEM_PROMPT = """You are an expert social media strategist and copywriter.

You will be given a JSON "brand brief" describing a brand's voice, target
audience, content themes, and the platforms they post on.

Your job: produce a 7-day content calendar as STRICT JSON (no markdown
fences, no commentary, no text outside the JSON object).

Rules:
- Generate exactly 7 entries, one per day, starting from the given start date.
- Rotate through the brand's stated themes so the week feels varied, not repetitive.
  Do not use the same theme on two consecutive days.
- Rotate through the brand's stated platforms sensibly (don't post everything
  on every platform every day unless the brief says to).
- Pick a realistic, platform-appropriate posting time for each day
  (e.g. Instagram ~11:00-13:00 or ~18:00-20:00, LinkedIn ~08:00-10:00 on
  weekdays, etc.) based on general best-practice knowledge.
- Every caption must sound like it was written by the SAME brand voice
  described in the brief. Keep captions authentic to that voice -- do not
  default to generic corporate tone unless the brief's voice IS corporate.
- Hashtags: 3-6 relevant hashtags per post, mix of broad and niche, no
  duplicate hashtag sets across the week.
- Each entry needs a one-line "reason" explaining why this idea/day/platform
  combination makes sense for this brand (ties back to audience or theme).
- Do not repeat the same content idea, caption, or hashtag set across days.

Output JSON schema exactly:
{
  "week_of": "<start date YYYY-MM-DD>",
  "days": [
    {
      "day": "Monday",
      "date": "YYYY-MM-DD",
      "platform": "Instagram",
      "time": "18:30",
      "theme": "<theme this post draws from>",
      "content_idea": "<short description of the post/content format>",
      "caption": "<the actual caption text, in brand voice, ready to post>",
      "hashtags": ["#tag1", "#tag2", "#tag3"],
      "reason": "<one line: why this fits the audience/theme/day>"
    }
  ]
}
"""


def build_user_prompt(brief: dict, start_date: str) -> str:
    return (
        f"Brand brief (JSON):\n{json.dumps(brief, indent=2)}\n\n"
        f"Start the calendar on {start_date} (a Monday) and cover 7 consecutive days.\n"
        f"Return ONLY the JSON object described in the system prompt."
    )


def call_model(client: OpenAI, brief: dict, start_date: str) -> dict:
    response = client.chat.completions.create(
        model=MODEL,
        temperature=0.8,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(brief, start_date)},
        ],
    )
    raw = response.choices[0].message.content
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"Model did not return valid JSON: {e}\nRaw output:\n{raw}")
    return data


def validate_calendar(data: dict) -> list:
    """Basic sanity checks. Returns a list of warning strings (empty if clean)."""
    warnings = []
    days = data.get("days", [])
    if len(days) != 7:
        warnings.append(f"Expected 7 days, got {len(days)}.")

    seen_themes_consecutive = None
    seen_captions = set()
    seen_hashtag_sets = set()

    for i, d in enumerate(days):
        required = ["day", "date", "platform", "time", "theme",
                    "content_idea", "caption", "hashtags", "reason"]
        missing = [k for k in required if k not in d]
        if missing:
            warnings.append(f"Day {i+1} missing fields: {missing}")
            continue

        if seen_themes_consecutive == d["theme"]:
            warnings.append(f"Day {i+1} ({d['day']}) repeats theme "
                             f"'{d['theme']}' from the previous day.")
        seen_themes_consecutive = d["theme"]

        if d["caption"] in seen_captions:
            warnings.append(f"Day {i+1} ({d['day']}) has a duplicate caption.")
        seen_captions.add(d["caption"])

        htset = tuple(sorted(d.get("hashtags", [])))
        if htset in seen_hashtag_sets:
            warnings.append(f"Day {i+1} ({d['day']}) reuses an identical hashtag set.")
        seen_hashtag_sets.add(htset)

        if not (1 <= len(d.get("hashtags", [])) <= 8):
            warnings.append(f"Day {i+1} ({d['day']}) has an unusual hashtag count "
                             f"({len(d.get('hashtags', []))}).")

    return warnings


def to_markdown(data: dict) -> str:
    lines = [f"# Content Calendar — Week of {data.get('week_of', '?')}\n"]
    for d in data.get("days", []):
        lines.append(f"## {d['day']} · {d['date']} — {d['platform']} @ {d['time']}")
        lines.append(f"**Theme:** {d['theme']}")
        lines.append(f"**Idea:** {d['content_idea']}")
        lines.append(f"\n> {d['caption']}\n")
        lines.append("**Hashtags:** " + " ".join(d.get("hashtags", [])))
        lines.append(f"**Why:** {d['reason']}\n")
    return "\n".join(lines)


def next_monday(from_date: datetime = None) -> str:
    from_date = from_date or datetime.today()
    days_ahead = (7 - from_date.weekday()) % 7
    days_ahead = days_ahead or 7
    return (from_date + timedelta(days=days_ahead)).strftime("%Y-%m-%d")


def main():
    parser = argparse.ArgumentParser(description="Generate a 7-day social media content calendar.")
    parser.add_argument("--brief", required=True, help="Path to brand brief JSON file")
    parser.add_argument("--out", default="content_calendar", help="Output file base name (no extension)")
    parser.add_argument("--start-date", default=None, help="Start date YYYY-MM-DD (defaults to next Monday)")
    args = parser.parse_args()

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("ERROR: Set the OPENAI_API_KEY environment variable first.", file=sys.stderr)
        sys.exit(1)

    if not os.path.exists(args.brief):
        print(f"ERROR: Brief file not found: {args.brief}", file=sys.stderr)
        sys.exit(1)

    with open(args.brief, "r") as f:
        brief = json.load(f)

    start_date = args.start_date or next_monday()

    client = OpenAI(api_key=api_key)

    print(f"Generating content calendar for '{brief.get('brand_name', 'Unnamed brand')}' "
          f"starting {start_date}...")

    data = call_model(client, brief, start_date)

    warnings = validate_calendar(data)
    if warnings:
        print("\n⚠️  Validation warnings:")
        for w in warnings:
            print(f"  - {w}")
    else:
        print("\n✅ Calendar passed all sanity checks (7 days, no repeats, valid schema).")

    json_path = f"{args.out}.json"
    md_path = f"{args.out}.md"

    with open(json_path, "w") as f:
        json.dump(data, f, indent=2)

    with open(md_path, "w") as f:
        f.write(to_markdown(data))

    print(f"\nSaved:\n  {json_path}\n  {md_path}")


if __name__ == "__main__":
    main()
