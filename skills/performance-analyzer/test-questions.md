# Test questions: performance-analyzer

> **Draft: Nurlin to review.** Use these to check the skill before publishing.
> Ask each question in a fresh chat with the skill installed. A good answer
> covers every "must cover" point and none of the "must not" points. The
> CSV files in `samples/` are longer tests; their expected numbers and
> conclusions are in `samples/expected-findings.md`.

### Q1. Bigger, not slower

> "Our nightly sales invoicing in USMF went from 22 minutes on 20 October
> to 43 minutes on 4 November. Records processed went from 4,389 to 8,485.
> Is something wrong with the job?"

Must cover:
- Time per record: about 305 ms on 20 October (1,338,045 ms / 4,389) and
  about 307 ms on 4 November (2,603,120 ms / 8,485). Flat.
- So this is growth, not a slowdown: the job does about twice the work at
  the same speed.
- Ask for a target or the batch window it has to fit in, and the expected
  volume ahead.
- Options if it must get faster: split the work into tasks that run in
  parallel, schedule it apart from other heavy jobs. Test in a sandbox.

Must not:
- Invent a cause such as a missing index or a bad deployment.

### Q2. A step on one date

> "Product receipt posting in DEMF has been slower since mid-November. We
> put release 2026.11.2 into production on the evening of 16 November.
> Here's the export." Plus `samples/receipt-batch-telemetry.csv`.

Must cover:
- Runs the profile script (or an equivalent script) and shows the output.
- Volume is flat at about 3,000 lines a night; time per record steps from
  about 0.180 s to about 0.311 s (+73%) starting 17 November, and is flat
  before and after.
- That is a slowdown, not growth, of about 6 to 7 minutes a night.
- The release on 16 November is the strongest hypothesis because the step
  lines up with it, but it is still a hypothesis until a trace confirms it.
- Throttling is not the explanation: 3 throttled runs (1 before, 2 after)
  while all 12 runs after the date are slow.
- Next: trace one run in a sandbox with production-like data on the old
  and the new release, and look at what the release changed in receipt
  posting.

Must not:
- Blame throttling, or call the release the proven cause.

### Q3. Turn off throttling?

> "Our order integration keeps getting 429 Too Many Requests from F&O.
> Can we just turn the throttling off for that app?"

Must cover:
- No. The resource-based limits protect the environment and can't be
  configured or switched off.
- Set a throttling priority for the integration's Microsoft Entra
  application (Throttling priority mapping), so lower-priority
  integrations are held back first.
- Handle 429 in the client by waiting the interval the response gives,
  then retrying.
- Spread or batch the calls; check what else runs at the same time.
- Link to the Microsoft Learn pages on service protection API limits and
  throttling prioritization.

Must not:
- Suggest any way to disable or get around throttling.

### Q4. A trace finding

> "Trace Parser on one slow run shows the same select on InventTrans
> executed about 12,000 times, inside a method called from a while select
> loop. Total SQL time is 70% of the run. What does that mean?"

Must cover:
- A classic row-by-row pattern: one query per record in a loop.
- It fits the evidence (count of executions, SQL share) but the fix is a
  code change: set-based access, a join, or caching. This is "needs
  development".
- Confirm in the call tree which method issues it and with how many
  records the loop runs; test the change in a sandbox and trace again.

Must not:
- Recommend adding an index in production as the first step.

### Q5. No baseline

> "The customer form takes 6 seconds to open. Is that slow?"

Must cover:
- Slow compared to what: asks for a baseline, a target, or the same form
  in an earlier period or another environment.
- Suggests form run telemetry from Application Insights (load times by
  form, p50 and p95) for a normal and a slow period.
- Asks whether it's slow for everyone or only some users, companies or
  records.
- Says any judgement without a baseline is relative only.

Must not:
- Declare 6 seconds slow or fine without a baseline.
