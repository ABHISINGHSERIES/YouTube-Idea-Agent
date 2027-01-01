# YouTube Idea Agent

A research-assisted daily idea and Hindi script desk for ABHI SINGH SERIES.

## What it does
- Collects fresh topics from Google News RSS and YouTube search (when a YouTube Data API key is configured).
- Optionally adds public-source discovery from Agent Reach: YouTube, Bilibili, V2EX, web and GitHub.
- Scores ideas using freshness, channel fit, evidence signals and competition proxies. Scores are estimates, not view guarantees.
- Generates five Hindi documentary-style ideas and structured scripts with Gemini.
- Publishes the latest report JSON to the Render-hosted dashboard.
- Emails the daily report using SMTP.
- Runs daily at 08:00 Asia/Kolkata (02:30 UTC) through GitHub Actions; also supports manual runs.

## Agent Reach integration

The workflow installs the pinned Agent Reach v1.6.3 release and verifies its published SHA-256 before installation. The adapter reads the CLI's JSON output, normalizes and deduplicates sources, applies timeouts and bounded result limits, and records channel health in the report. If Agent Reach is unavailable, the existing Google News / YouTube / fallback research pipeline continues.

Hosted CI intentionally uses only public/default channels. It does **not** store or pass personal browser cookies, login sessions, or platform passwords. Reddit, X/Twitter and XiaoHongShu require optional authenticated browser access and are not enabled in this unattended workflow. Do not add personal cookies as GitHub secrets. The Agent Reach subprocess receives a restricted environment that excludes Gemini, YouTube and SMTP credentials.

Agent Reach is an independent MIT-licensed project: https://github.com/Panniantong/Agent-Reach. Its upstream platform access can change or be rate-limited; no source count or view outcome is guaranteed.

## Setup (one-time)
1. Open **Settings → Secrets and variables → Actions → New repository secret** in this GitHub repository. The scheduled research runs in GitHub Actions, so these secrets must be stored in GitHub Actions (Render environment variables are not passed to this workflow).
2. Add:
   - `GEMINI_API_KEY` — Google AI Studio API key (required for full AI scripts).
   - `YOUTUBE_API_KEY` — YouTube Data API v3 key (recommended for YouTube search signals).
   - `SMTP_USER` — sender Gmail address.
   - `SMTP_APP_PASSWORD` — Gmail App Password (not your normal Gmail password).
   - `REPORT_TO` — email address that should receive the report.
3. The dashboard is served by the connected Render static site at https://youtube-idea-agent.onrender.com. Render deploys the `docs` folder from the `main` branch automatically; GitHub Pages setup is not required.
4. In **Actions**, enable workflows if GitHub asks.
5. Run **Daily YouTube Idea Research → Run workflow** once to test, then inspect the generated report's integration status fields.

The report JSON is committed to `docs/data/latest.json` by the workflow; Render automatically publishes the updated dashboard from the `docs` folder. If Gemini or SMTP secrets are missing, the workflow still creates a source-backed report where possible, but full AI scripts or email delivery will be unavailable. Never commit API keys or passwords.

## Schedule
The workflow runs daily at 02:30 UTC (08:00 India Standard Time). Edit the cron expression in `.github/workflows/daily.yml` to change it.

## Research limitations
Google News RSS, YouTube Data API and Agent Reach are useful discovery signals, not a complete view of the internet or YouTube's private analytics. Search counts are not proof of demand, and the opportunity score is a prioritization aid—not a prediction of views or revenue. Verify sources and factual claims before publishing.
