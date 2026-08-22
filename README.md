# Local-OPS Pulse

> I didn't want to build another AI chatbot inside Slack or Teams. Local-OPS Pulse is a small local layer that quietly watches the work arriving across the apps you already use, figures out what actually needs your attention, and keeps the context on your own machine.

## What it is

Local-OPS Pulse is a **Windows-first, local-only work intelligence layer**.

After the user explicitly grants notification access, it can observe Windows toast notifications from apps such as Outlook, Teams, Slack, browsers, and other apps that publish notifications through Windows.

A small local model then turns the incoming stream into:

- important vs low-priority work
- sales / support / billing / operations / follow-up categories
- suggested next action
- suggested owner
- deadline and money extraction
- a short reply draft
- a local action queue that combines related work across apps

The point is not to replace Slack AI, Teams Copilot, or email AI. Those tools understand their own product. **Local-OPS Pulse tries to understand the work across products.**

## Example

Slack:

> Client wants revised pricing by 4 PM.

Email:

> Please send the updated contract too.

Teams:

> Finance approved ₹4.2L.

Local-OPS Pulse can surface:

> **Acme — proposal revision**  
> Due: today, 4 PM  
> Pricing approved: ₹4.2L  
> Still needed: revised contract  
> Next: prepare proposal + contract for review.

## Privacy / local-first constraints

Normal operation is designed around:

- no OpenAI API key
- no Anthropic API key
- no Gemini API key
- no cloud AI inference
- no cloud database
- no account
- no message persistence database
- local UI bound to `127.0.0.1`
- local GGUF model through `llama.cpp`

The current source repo downloads the GGUF once because GitHub is not a good place to store a ~1 GB model binary. A packaged installer can ship the model beside the application so even first launch can be offline.

## Model

Default:

**Qwen2.5-1.5B-Instruct GGUF, Q4_K_M**

The model is small enough for a laptop-class local prototype while still being useful for short classification, extraction, prioritization, and drafting tasks.

## Important platform limitation

This project does **not** claim it can secretly read every application.

The Windows MVP only processes notifications that:

1. are exposed through the Windows notification system, and
2. the user has explicitly granted permission to access.

Apps or notification types that Windows does not expose are not available to this MVP.

## Run on Windows

### 1. Create the environment

```powershell
py -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Install the local model once

```powershell
python install_model.py
```

### 3. Start Local-OPS Pulse

```powershell
python run.py
```

The app opens the local dashboard at:

```text
http://127.0.0.1:7860
```

The first Windows run asks for notification-listener permission.

## Demo without Windows notification access

```powershell
python demo.py
```

This injects simulated Slack / email / Teams-style events into the same local processing pipeline so the cross-app behavior can be demonstrated without connecting real work accounts.

## Why this could save 20+ hours/week

The 20+ hour claim should be **measured, not assumed**.

A realistic one-week pilot would measure how much time a team currently spends:

- checking multiple apps
- triaging messages
- identifying what is actually urgent
- reconstructing context spread across tools
- remembering follow-ups
- drafting repetitive responses

Then compare that baseline against the Local-OPS Pulse workflow.

For example, if a team handles 300 actionable items per week and reduces average triage/context/reply work from ~6 minutes to ~1.5 minutes of review, that is ~22.5 hours/week.

That is a hypothesis for a pilot, not a guaranteed saving.

## One-week build approach

**Day 1** — shadow the workflow and measure where time is actually lost.  
**Day 2** — capture Windows notifications with explicit permission and normalize events.  
**Day 3** — add local classification, extraction, priorities, and reply drafts.  
**Day 4** — correlate related work across apps into local work threads.  
**Day 5** — add system tray UX, allow-listing, confidence thresholds, and ignore rules.  
**Day 6** — replay historical/synthetic notification streams and measure accuracy + edit rate.  
**Day 7** — pilot with a small team and compare before/after handling time.

## Architecture

```text
Windows notifications
        |
        v
UserNotificationListener
        |
        v
Allow-list + dedupe
        |
        v
Local event normalizer
        |
        v
Qwen 1.5B GGUF / llama.cpp
        |
        +----> priority / intent / next action / reply
        |
        v
Local in-memory work graph
        |
        v
Cross-app correlation
        |
        v
127.0.0.1 dashboard + system tray
```

## Safety choices

- explicit user permission
- allow-list apps
- no automatic sending in the MVP
- human approval for suggested replies/actions
- no cloud inference
- no persistent message database
- low-confidence items remain visible rather than being silently automated

## Repo layout

```text
run.py
demo.py
install_model.py
localops/
  engine.py
  state.py
  windows_listener.py
  tray.py
templates/
  index.html
```

## Status

This is an MVP / application demo, not a claim of universal OS-level integration. The Windows notification listener is the real integration path; `demo.py` exists so the workflow can be shown safely and quickly.
