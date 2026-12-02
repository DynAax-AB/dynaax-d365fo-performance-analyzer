# Reading F&O performance signals

> **Draft: Nurlin to review.** Working notes. Check the specifics against
> Microsoft Learn and against the telemetry your own environment sends.

Source: [Performance troubleshooting using tools in Lifecycle Services](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/lifecycle-services/performancetroubleshooting)

## Where the time can go

Place the slow time in one of these buckets before you guess at a cause.

| Bucket | What it looks like | Evidence that shows it |
|---|---|---|
| Waiting to start | Long gap between the scheduled time and the start of execution | Batch job history (scheduled start against actual start), batch job occurrence telemetry |
| Application code | Most time in X++ methods, many calls per record | Trace Parser call tree, X++ tab sorted by exclusive time |
| SQL | Most time in database calls; few long statements or many short ones | Trace Parser database calls, query text and plan |
| Blocked | Statements waiting on locks held by another process | SQL Insights blocking views in Lifecycle Services while it happens |
| External call | Time spent waiting on a web service or another system | Trace Parser (time outside X++ and SQL), custom telemetry around the call |
| Throttled and retrying | Runs flagged as throttled, retries, HTTP 429 responses | Batch throttling telemetry, integration logs, retry counts |

## Patterns

| Signal in the evidence | Usual reading | Confirm with |
|---|---|---|
| Total time rising, time per record flat | Growth: more work at the same speed | Volume trend; the script's split of the change into volume and time per record |
| Time per record rising | Slowdown: data skew, plan change, contention, added customization | Change point against the release and data calendar |
| Time per record steps up on one date | Something changed that day: deployment, platform update, configuration, data import, a new job in the same window | Release calendar; a trace before and after the date in a sandbox |
| Time per record creeps up with no step | Tables the process reads keep growing; clean-up not running; skew in a few large records | Table sizes over time; clean-up job history |
| The same statement runs thousands of times in one trace | Row-by-row access (one query per record) | Trace Parser call tree; code review of the loop |
| A few statements, each very long | Missing index, poor plan, large scan | Query text and plan in a sandbox with production-like data |
| Long wait before execution in batch history | Not enough batch capacity in that window, batch group mapping, priority | Other jobs scheduled at the same time; batch queue and thread telemetry |
| Throttled flags or 429 responses, retries rising | Resource-based throttling of batch or API traffic | What the flag records; the load from other jobs and integrations at that time |
| Slow only for some companies, sites or users | Data skew, or the cost of security policies on large tables | Compare the parameters of slow and fast runs |
| Errors followed by re-runs | Retry storm: the same work done twice | Exception telemetry around the slow runs |
| Duration and volume strongly correlated | Not proof that volume explains everything | Check time per record and the change point as well |

## Throttling is a symptom to explain, not a switch to turn off

- A throttled run can be slow because it waited, or it can be throttled
  because the environment was already busy. Both read the same in a flag
  column. Check whether the slow runs and the throttled runs are the same
  runs, and whether time per record moves with the retry count.
- If time per record is the same on runs with 2 retries and runs with 5,
  the retries alone don't explain the slowdown.
- If only a few runs are throttled and the slowdown affects every run, the
  throttling isn't the cause.
- For integrations, the levers are the throttling priority of each
  integration, clients that wait for the time the response asks before
  retrying, and spreading the load. The limits themselves aren't something
  you configure.

## Batch levers (discuss, then test in a sandbox)

- Split the work into smaller tasks so several batch threads share it.
- Avoid one transaction around the whole run.
- Schedule heavy jobs apart, and check which batch group and servers they
  use.
- Use set-based operations where the business logic allows it.
- Make sure clean-up jobs run for the history and staging tables the
  process reads.

<!-- REVIEW: confirm the batch levers above against current Learn guidance on batch bundling and priority-based scheduling, and add links if a stable page exists. -->

## Capturing better evidence

- Trace one scenario per trace, in a sandbox with production-like data.
  Run it once to warm up before tracing.
- Record the exact start and end time of a slow run so telemetry can be
  filtered to it.
- Keep a baseline export from a period when performance was acceptable.
- Export the same columns for the normal and the slow period, so they can
  be compared row for row.
