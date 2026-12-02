# D365 F&O performance analyzer

[![Check skills](https://github.com/DynAax-AB/dynaax-d365fo-performance-analyzer/actions/workflows/check.yml/badge.svg)](https://github.com/DynAax-AB/dynaax-d365fo-performance-analyzer/actions/workflows/check.yml)
![Status: draft for review](https://img.shields.io/badge/status-draft%20for%20review-orange)
![Read-only](https://img.shields.io/badge/access-read--only-0d9488)
[![Works with Claude and Copilot Studio](https://img.shields.io/badge/works%20with-Claude%20%C2%B7%20Copilot%20Studio-8A2BE2)](docs/install.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**Is your batch getting slower, or just bigger?**

A free AI skill that explains why something in Dynamics 365 Finance and
Supply Chain Management (F&O) is slow: a batch job, a form, an integration
or a whole process. Give it the evidence you already have, such as an
Application Insights export, batch job history or a Trace Parser finding.
It profiles the numbers, tells growth apart from a real slowdown, finds the
date things changed and tells you what to capture next.

> **Status: draft.** The method and patterns are waiting for review by an
> experienced F&O performance specialist before the first release. Use the
> analysis as a structured first look, not a diagnosis.

## What problem this solves

"The nightly job is slow" usually starts a long thread of guesses. Someone
blames the last release, someone blames the database, someone wants to
turn off throttling. Meanwhile the numbers that would settle it sit in a
telemetry export nobody has time to work through.

The first question is simple and often skipped: **is each record taking
longer, or are there just more records?**

- Total time rising with **flat time per record** is **growth**. The job
  is doing more work at the same speed. That's a capacity question.
- **Rising time per record** is a **slowdown**. Something changed. That's
  an investigation, and the date it started is the best clue.

This repo teaches an AI assistant to answer that question from the
numbers, then work through the rest like a performance specialist would:
where the time goes, what changed and when, which hypotheses fit, and what
evidence would confirm them.

It only reads what you give it. It never connects to F&O, Lifecycle
Services or Azure, and never changes anything.

## How it works

```mermaid
flowchart LR
    user["🧑‍💼 <b>Admin or developer</b><br/>a job, form or<br/>integration is slow"]
    evidence["📄 <b>The evidence</b><br/>telemetry CSV, KQL results,<br/>batch history, a trace"]
    ai["🤖 <b>AI assistant</b><br/>Claude, Claude Code<br/>or Copilot Studio"]
    skill["🧩 <b>performance-analyzer</b><br/>method, patterns and<br/>a profile script"]
    answer["📝 <b>Analysis</b><br/>growth or slowdown,<br/>change date, hypotheses,<br/>what to capture next"]
    owner["🛠️ <b>Environment owner</b><br/>tests changes<br/>in a sandbox"]

    user --> evidence --> ai
    skill -- "loaded for<br/>performance questions" --> ai
    ai --> answer
    answer -- "capture more<br/>evidence" --> user
    answer -.-> owner

    classDef people fill:#fce7f3,stroke:#db2777,stroke-width:2px,color:#0f172a
    classDef input fill:#fef3c7,stroke:#d97706,stroke-width:2px,color:#0f172a
    classDef ai fill:#dbeafe,stroke:#2563eb,stroke-width:2px,color:#0f172a
    classDef skill fill:#ede9fe,stroke:#7c3aed,stroke-width:2px,color:#0f172a
    classDef output fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#0f172a
    class user,owner people
    class evidence input
    class ai ai
    class skill skill
    class answer output
```

The skill is instructions, reference notes and one small Python script for
the AI assistant. The script reads a CSV file and prints numbers; it uses
only the Python standard library and never writes or sends anything.

## What it checks

| Step | What you get |
|---|---|
| Profile the data | Row count, time range, p50, p95 and max duration, time per record, a per-day trend, failures, throttled runs and retries |
| Growth or slowdown | Volume and time per record at the start and end of the period, and how much of the rise comes from each |
| Find the change point | The date time per record stepped up or down, the size of the step and how clear it is |
| Locate the time | Waiting to start, application code, SQL, blocking, external calls, or throttling and retries |
| Rank hypotheses | Each one marked VERIFIED, HYPOTHESIS or MISSING EVIDENCE, with how to confirm it |
| Recommend | Split into measure first, low-risk tuning, needs development and needs Microsoft support |

The script picks the timestamp, duration and record count columns by name
and says which ones it used. You can name them yourself:

```bash
python3 skills/performance-analyzer/scripts/profile_telemetry.py runs.csv --time timestamp --duration durationMs --records recordsProcessed
```

The method is in [SKILL.md](skills/performance-analyzer/SKILL.md). The
patterns are in
[references/perf-signals.md](skills/performance-analyzer/references/perf-signals.md),
and what each evidence source can and can't tell you is in
[references/evidence-sources.md](skills/performance-analyzer/references/evidence-sources.md).

## Example

A real analysis from Claude following the draft skill, of
[samples/receipt-batch-telemetry.csv](samples/receipt-batch-telemetry.csv):

![Claude telling growth apart from a slowdown in a batch job export](docs/images/example-growth-vs-slowdown.png)

## Try it on the samples

[samples/](samples/) has two made-up batch job exports:

- `invoice-batch-telemetry.csv`: a nightly invoicing job that grows every
  night and then, on one date, also gets slower per record.
- `receipt-batch-telemetry.csv`: a nightly receipt posting job with flat
  volume that steps up in time per record on one date, with a few
  throttled retries along the way.

[expected-findings.md](samples/expected-findings.md) lists the numbers the
script prints and the conclusions a good answer must reach for each. Give
the assistant one and compare.

## Install

**Claude (web or desktop app):** download `performance-analyzer.zip` from
Releases, then Customize > Skills > + > Create skill > Upload a skill.

**Claude Code:**

```text
/plugin marketplace add DynAax-AB/dynaax-d365fo-performance-analyzer
/plugin install d365fo-performance-analyzer@d365fo-performance-analyzer
```

Then, in a folder with your export: *"Why is our nightly invoicing job
getting slower? The export is in runs.csv."*

**Copilot Studio:** upload the skill to your agent under Build > Skills > Add
skill > Upload a skill. The install guide shows how to package it.

Full steps: [docs/install.md](docs/install.md).

## Accuracy

- The skill is written from scratch and links to
  [Microsoft Learn](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/monitoring-telemetry/monitoring-overview)
  for the official documentation. Points still to be confirmed are marked
  `REVIEW` in the files.
- The assistant states only numbers that are in your files or computed
  from them, and labels every cause as a hypothesis until evidence
  confirms it.
- It never recommends turning off throttling, service protection or
  security, and never suggests changing production without a sandbox test.
- An analysis doesn't replace a trace, a performance test or a support
  case with Microsoft.
- This is a community project. It isn't affiliated with or endorsed by
  Microsoft.

Missed a finding, or blamed the wrong thing? Please
[open an issue](CONTRIBUTING.md#ways-to-help).

## Contributing

New patterns, script checks and samples are welcome. See
[CONTRIBUTING.md](CONTRIBUTING.md) for the formats and the checks to run.

## Licence

[MIT](LICENSE). Free to use, change and share.
