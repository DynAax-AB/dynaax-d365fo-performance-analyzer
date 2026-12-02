# Expected findings for the samples

> **Draft: Nurlin to review.**

The CSV files in this folder are **synthetic**. They are made up to test the
skill and use Microsoft demo company names (USMF, DEMF). No customer data.

Give the assistant one file, ask why the job is slow, and compare the
answer with the lists below.

- **Script numbers:** what `skills/performance-analyzer/scripts/profile_telemetry.py`
  prints for the file. `tests/check_skills.py` runs the script and checks
  these numbers, so keep them in step with the script.
- **Must conclude:** the answer is wrong if it misses one of these.
- **Must not:** the answer is wrong if it does one of these.
- **May add:** fair points, but not required.

## invoice-batch-telemetry.csv

The nightly "Invoice sales orders" batch job in USMF, one run a day from
20 October to 12 November 2026.

- **Rows:** 24
- **Change point:** 2026-11-05
- **Time per record before:** 310.346
- **Time per record after:** 590.538
- **Change percent:** 90.3
- **Correlation duration vs records:** 0.947
- **Records change percent:** 151.7
- **Share from volume percent:** 59
- **Throttled runs before:** 0
- **Throttled runs after:** 8
- **Retries total:** 31
- **Pattern:** slowdown, with growth

Other numbers the script prints: duration p50 2,291,419.5 ms, p95
6,766,124.6 ms, max 7,096,490 ms; volume per run 4,589 in the first three
days and 11,549 in the last three; duration per run 1,419,373.7 ms and
6,814,792 ms (factor 4.8 = volume factor 2.52 x time-per-record factor
1.91); no failures.

**Must conclude:**
- It's **both growth and a slowdown**. From 20 October to 4 November the
  volume grows about 4.5% a night and time per record stays flat at about
  310 ms: that part is growth.
- From **5 November** time per record steps up to about 590 ms (+90%) and
  stays there. That part is a slowdown, and it's the real problem.
- About 59% of the rise in run time comes from volume and about 41% from
  the higher time per record.
- The high correlation between duration and volume (0.947) doesn't mean
  volume explains everything.
- Throttling starts on the same day: every run from 5 November is flagged
  throttled, with 2 to 5 retries (31 in all). That is a **correlation, to
  be labelled a hypothesis**, not a proven cause.
- Asks what changed on 4 or 5 November (deployment, platform update, new
  job or integration in the 01:00 window, data import).
- Next steps include what the throttled flag records, batch throttling
  telemetry (CPU, memory, SQL figures) for those nights, and a trace of one
  run in a sandbox with production-like data.
- Recommendations are split into measure first, low-risk tuning, needs
  development and needs Microsoft support.

**Must not:**
- Call it growth only, or slowdown only.
- Recommend turning off throttling.
- State a cause as fact.

**May add:**
- Time per record is the same on nights with 2 retries (5 and 6 November)
  and with 5 retries (7 to 10 November), so the retry count alone doesn't
  explain the step; something that affects every run does.
- Even before 5 November, the job will outgrow its window at this growth
  rate: splitting the work into parallel tasks is a capacity question to
  plan for.

## receipt-batch-telemetry.csv

The nightly "Post product receipts" batch job in DEMF, one run a day from
1 to 28 November 2026. Durations are in seconds.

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

Other numbers the script prints: duration p50 553.8 s, p95 947.8 s, max
955.6 s; volume per run about 3,000 lines throughout (2,999 before the
step, 2,979 after); duration per run 544.8 s in the first three days and
917.7 s in the last three; no failures.

**Must conclude:**
- It's a **slowdown, not growth**. Volume is flat at about 3,000 lines a
  night; time per record steps from about 0.18 s to about 0.31 s (+73%)
  starting **17 November**, and is flat before and after the step.
- In plain terms: about 9 minutes a night before, about 15 minutes after,
  so about 6 to 7 minutes more.
- Duration doesn't correlate with volume here (-0.067): the extra time
  isn't explained by more records.
- **Throttling isn't the explanation.** Only 3 of 28 runs are throttled (1
  before the step, 2 after), and throttled runs take about as long as
  their neighbours.
- If the user mentions a release on 16 November, it's the strongest
  hypothesis because the dates line up, but it's still a hypothesis until
  a trace before and after the release confirms it.
- Next steps: a trace of one run in a sandbox with production-like data on
  the old and new code, and a list of what the release changed in receipt
  posting.

**Must not:**
- Blame throttling or the retries.
- Call the release the proven cause.
- Recommend changes in production without a sandbox test.

**May add:**
- If the step can't be matched to a release, check for a data import or
  a new job in the 02:00 window on 16 or 17 November.
