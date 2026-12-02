# Evidence sources: what each can tell you

> **Draft: Nurlin to review.** Checked against Microsoft Learn in December
> 2026. Tools and screens change; confirm before you send someone to them.

## Summary

| Source | Good for | Can't tell you |
|---|---|---|
| Application Insights (the Monitoring and telemetry feature) | Trends over days and weeks: form load times, X++ exceptions, batch job and task start and stop, batch throttling events, DMF jobs, custom signals | The call tree inside one run |
| Trace Parser trace | One captured scenario in detail: X++ call tree, time per method, database calls and how often each runs | Trends; anything outside the captured window |
| SQL Insights in Lifecycle Services | What is running and what is blocked right now | History, top queries over time, plans (most of these reports were removed) |
| Query Store on a database you can query | Expensive queries and plan changes over time | Why the application sent the query |
| Batch job history | Scheduled, start and end time, status per run and task | What happened inside a task |
| Performance test reports | Repeatable timings under a known load | How production behaves with real data shapes |

## Application Insights (Monitoring and telemetry)

Source: [Monitoring and telemetry overview](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/monitoring-telemetry/monitoring-overview)

- F&O can send telemetry straight to an Application Insights resource that
  the customer owns. Microsoft doesn't use this data for support, so the
  customer has to set it up and keep it.
- It's turned on with the **Monitoring and Telemetry** feature in Feature
  management, then set up under **System administration > Monitoring and
  Telemetry parameters**: environments are mapped to a mode (development,
  test or production), each mode to an Application Insights connection,
  and each signal type is switched on in the **Configure** tab.
  ([Get started](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/monitoring-telemetry/monitoring-getting-started))
- Out-of-the-box signals include form runs (with load times), X++
  exceptions, warehouse telemetry, batch telemetry and DMF telemetry.
  ([Available telemetry](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/monitoring-telemetry/monitoring-available-telemetry))
- Batch telemetry needs a recent version (10.0.44 or 10.0.45 at a minimum
  build, with batch job occurrence signals from later builds). It covers
  job occurrence start and completion, task start and stop, **batch
  throttling** (with CPU, memory and SQL DTU figures), scheduling failures,
  queue sizes and active threads.
- Teams can add their own signals from X++.
  ([Add custom telemetry signals](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/monitoring-telemetry/monitoring-developer-add-custom-signals))
- Column and event names depend on the signal, the export and any custom
  query. Use the names in the file you're given.

<!-- REVIEW: Nurlin's notes mentioned "long queries" as an Application Insights signal. The Available telemetry page (checked December 2026) doesn't list one. Confirm whether a long-running query signal exists before mentioning it. -->
<!-- REVIEW: the exact customDimensions field names for batch telemetry (job ID, class name, duration) aren't on Learn; check against a real export before naming them. -->

## Trace Parser

Source: [Capture a trace](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/perf-test/trace-trace-tutorial)

- A trace is captured in the web client from **Help > Trace**. Users other
  than administrators need the **System tracing user** role; remove it
  afterwards.
- There's an option to include SQL parameter values. They can contain
  business data, so treat the trace file as sensitive and delete it when
  you're done.
- Client traces are capped at 1 GB. For a scenario longer than a minute or
  two, take several short traces of about 30 seconds each. Run the
  scenario once before tracing so warm-up work doesn't fill the trace.
- An uploaded trace is deleted after seven days. A downloaded trace is
  opened in the desktop Trace Parser, which is installed on development
  environments.
  ([Trace parser](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/perf-test/trace-parser))
- The call tree and the X++ tab show inclusive and exclusive time and the
  number of database calls, which is how row-by-row access shows up.

<!-- REVIEW: confirm whether teams should capture traces in production at all, or only in a sandbox with production-like data. Learn doesn't forbid production tracing; the skill recommends a sandbox. -->

## SQL Insights in Lifecycle Services

Source: [Performance troubleshooting using tools in Lifecycle Services](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/lifecycle-services/performancetroubleshooting)

- Found under **Environment monitoring > SQL Insights** for a sandbox or
  production environment.
- What is left: a live view of running and blocking statements, the
  current blocking tree, currently running queries, and an action to end a
  SQL process (which rolls back its work and is recorded in the
  environment history).
- Many older reports and actions were removed: most expensive queries,
  query plans, wait statistics, index and statistics actions and plan
  guides. Microsoft's position is that the platform now tunes these
  automatically, and that performance problems go to support with the
  areas and time frames affected.
  ([Query cookbook](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/lifecycle-services/querycookbook))
- Lifecycle Services monitoring is being rebuilt on Application Insights,
  and parts of it have been switched off since September 2024.
  ([Monitoring and diagnostics tools in Lifecycle Services](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/lifecycle-services/monitoring-diagnostics))
- Ending a SQL process is a change to a live system. The skill never
  suggests it as a step for the user to take on their own; a person who
  owns the environment decides.

## Query Store

- Microsoft's implementation guidance lists Query Store as a tool to
  review expensive queries over time.
- A sandbox database can be opened for up to eight hours with
  just-in-time access from Lifecycle Services and queried with SQL Server
  Management Studio. Ask for the read-only account: analysis never needs
  write access.
  ([Enable just-in-time database access](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/database/database-just-in-time-jit-access))
- The Learn page describes this for sandbox environments only. To look at
  production query behaviour, copy production to a sandbox, or raise a
  support case.

<!-- REVIEW: confirm that just-in-time database access isn't available for production, as the Learn page only describes sandboxes. -->

<!-- REVIEW: Learn doesn't say clearly whether Query Store data is available and useful on a sandbox reached through just-in-time access, or what permissions it needs. Confirm before telling users to rely on it. -->

## Throttling

Sources: [Service protection API limits](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/data-entities/service-protection-api-limits),
[Throttling prioritization](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/data-entities/priority-based-throttling)

- **Resource-based** limits throttle OData and custom service requests
  when web server resources (such as CPU and memory) pass a threshold. The
  caller gets HTTP 429 "Too Many Requests". These limits aren't
  configurable.
- **User-based** limits (requests, execution time and concurrent requests
  per user per web server) were announced, then made optional, and are
  disabled from version 10.0.36.
- The lever you control is **Throttling priority mapping** (System
  administration > Setup): give each integration, by Microsoft Entra
  application or user, a priority of Low, Medium or High. Low priority
  integrations are throttled first. It needs the System administrator or
  Integration priority manager role.
- Clients should handle 429 by waiting for the interval the response
  gives and then retrying.
  ([Retry operations](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/data-entities/service-protection-retry-operations))
- Some services are exempt from the API limits, including the Data
  management import and export framework and recurring integrations.
- **Batch throttling** is a separate thing: the batch framework holds back
  batch work when the environment is under resource pressure, and the
  batch telemetry signal records it. A "throttled" column in a batch
  export most likely means this, not API throttling. Ask.

<!-- REVIEW: Learn has no stand-alone page on batch throttling that we could find (December 2026); the description above comes from the batch telemetry signal list. Confirm how batch throttling decides and whether it can delay or slow a running task. -->

## Batch job history

Source: [Batch processing overview](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/sysadmin/batch-processing-overview)

- Gives scheduled start, actual start, end and status per job and task.
  A long gap between scheduled and actual start points at capacity or
  scheduling, not at the job's own code.
- Priority-based scheduling decides which waiting work runs first.
  ([Priority-based batch scheduling](https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/sysadmin/priority-based-batch-scheduling))

## What to ask for, by question

| Question | Ask for |
|---|---|
| Is this job getting slower or bigger? | One row per run with start time, duration and records processed, for a normal period and the slow period |
| What changed on that date? | The release and update calendar, data imports, new jobs or integrations in the same window |
| Where inside the run does the time go? | A Trace Parser trace of one run, or 30-second slices of it, in a sandbox with production-like data |
| Is it blocking? | SQL Insights live view or blocking tree, captured while it's slow |
| Is it throttling? | What the throttled flag records, batch throttling telemetry, integration call rates and their throttling priority |
| Is this form slow? | Form run telemetry (load times by form, with p50 and p95) for a normal and a slow period |
