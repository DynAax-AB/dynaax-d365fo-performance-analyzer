# Contributing

Thanks for helping. A performance analysis is only useful if it's right, so
every change is checked by someone who works on F&O performance.

## Ways to help

- **Report a wrong analysis.** Open an issue with made-up rows that show
  the problem, what the analysis said and what it should have said. Never
  paste customer data, user names, environment names or secrets.
- **Improve a pattern.** Sharpen a signal, its usual reading or how to
  confirm it in `references/perf-signals.md`.
- **Improve an evidence source.** Correct what a tool can or can't show in
  `references/evidence-sources.md`, with a Microsoft Learn link.
- **Improve the script.** Better column detection, a new date format, a
  new flag column. Keep it read-only and standard library only.
- **Add a sample.** A small synthetic CSV that shows one clear story, with
  its expected numbers and conclusions.

## Where things live

- `skills/performance-analyzer/SKILL.md`: the method and the answer format.
- `skills/performance-analyzer/references/perf-signals.md`: patterns, what
  they usually mean and how to confirm them.
- `skills/performance-analyzer/references/evidence-sources.md`: what each
  evidence source can tell you, how to capture it, and the throttling
  rules.
- `skills/performance-analyzer/scripts/profile_telemetry.py`: the profile
  script.

## Samples

Samples are in `samples/`, one `.csv` file each, with a section in
`samples/expected-findings.md` named after the file. Each section lists the
script's key numbers in this form:

```markdown
- **Rows:** 28
- **Change point:** 2026-11-17
- **Time per record before:** 0.18
- **Time per record after:** 0.311
- **Change percent:** 72.9
- **Correlation duration vs records:** -0.067
- **Records change percent:** -1.7
- **Share from volume percent:** 0
- **Throttled runs before:** 1
- **Throttled runs after:** 2
- **Retries total:** 4
- **Pattern:** slowdown
```

Then **Must conclude:**, **Must not:** and, if useful, **May add:** lists.
The checks run the script on every sample and compare its output with these
numbers, so update them together. Use Microsoft demo companies (USMF, DEMF)
and say the data is synthetic.

## Rules for content

- **Your own words.** Don't copy text from Microsoft Learn, blogs, books or
  other checklists. Link to the source instead.
- **No customer data.** Samples and examples are made up. No customer
  names, environment names, tenant IDs or real secrets.
- **Say when you're not sure.** Leave a comment in the file:
  `<!-- REVIEW: what needs checking -->`.
- **Never suggest turning off throttling, service protection or
  security.** Never suggest a change to production without a sandbox test.
- **No product promotion.** No links to paid products or services.

## Check your changes

With Python 3 installed:

```bash
python3 tests/check_skills.py
```

This checks the skill frontmatter and sections, the test questions, the
links, that the script is read-only and standard library only, and that
the script prints the expected numbers for every sample. To also check
that every link still opens:

```bash
python3 tests/check_skills.py --online
```

The same checks run on every pull request.

## Review

The maintainer reviews every pull request and may run the samples through
the skill. When the method has been checked, the skill's status changes to
`reviewed` and `checked-against` names the F&O version.
