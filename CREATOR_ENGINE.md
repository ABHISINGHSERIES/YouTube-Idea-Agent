# Creator Intelligence Engine

A standard-library-only local toolkit added to YouTube Idea Agent. Inspired by the workflow categories in Jake Schincariol's MIT-licensed YouTube Agent Skill; this implementation is independently written and does not copy its source files.

## Commands

Python 3.10+; no third-party packages or API keys are needed for these local tools.

- python creator_engine.py hook-score "ISRO ने चाँद पर यह कदम क्यों उठाया?"
- python creator_engine.py package-lint --title "भारत का चंद्र मिशन कैसे बदला?" --thumbnail "चाँद पर भारत"
- python creator_engine.py transcript transcript.srt --chapter-minutes 2
- python creator_engine.py retention retention.csv
- python creator_engine.py outliers videos.json

## Input formats

- transcript: SRT/VTT-style timestamp blocks (HH:MM:SS,mmm --> HH:MM:SS,mmm).
- retention.csv: columns time (or timestamp) and retention (or percentage). Time can be seconds or HH:MM:SS.
- videos.json: array of objects with channel (or channel_title) and views.

## Outputs

- Hook score: transparent heuristic signals and concrete rewrite advice.
- Package lint: title length, title/thumbnail word overlap and clarity checks.
- Transcript: chapter suggestions, possible Shorts segments, filler and long-pause review points.
- Retention: material drops between supplied data points.
- Outliers: videos ranked against each channel's own sample median, not raw views across unequal channels.

All outputs are editorial assistance, not predictions. Listen to transcripts, verify sources and review recommendations before publishing. The tools never access private analytics, log in to accounts, upload, edit, or publish videos.
