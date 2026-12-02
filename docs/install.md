# Install the skill

Pick the tool you use. The skill is the folder `skills/performance-analyzer/`,
with a `SKILL.md` file, a `references/` folder and a `scripts/` folder with
the profile script.

<!-- REVIEW: Nurlin to walk through each method once and update the screen names if they've moved. -->

- [Claude on the web or desktop app](#claude-on-the-web-or-desktop-app)
- [Claude Code](#claude-code)
- [Microsoft Copilot Studio](#microsoft-copilot-studio)
- [Other AI assistants](#other-ai-assistants)

---

## Claude on the web or desktop app

Skills work in claude.ai and the Claude desktop app on plans where Skills are
available. Code execution and file creation must be turned on under
**Settings > Capabilities**; the skill needs them to run the profile script
on your CSV. On Team and Enterprise plans, an owner controls this.

1. Download `performance-analyzer.zip` from the repository's **Releases**
   page. Or build it yourself (see [Build the zip file](#build-the-zip-file)).
2. In Claude, open **Customize > Skills**.
3. Select **+**, then **+ Create skill**, then **Upload a skill**, and upload the
   zip.
4. Turn the skill on from its row in the list.
5. Start a new chat, attach a CSV export (or one of the files in `samples/`)
   and ask: *"Why is this batch job getting slower?"* Claude picks the
   skill by itself.

Team and Enterprise admins can also add the skill for everyone in the
organization.

### Build the zip file

The zip must contain the skill folder at the top level
(`performance-analyzer/SKILL.md`).

With Python 3 installed, from the repository folder:

```bash
python3 scripts/build_zips.py
```

The zip is written to `dist/`.

Without Python, on Windows PowerShell:

```powershell
Get-ChildItem skills -Directory | ForEach-Object {
  Compress-Archive -Path $_.FullName -DestinationPath "dist\$($_.Name).zip" -Force
}
```

(Create the `dist` folder first.)

---

## Claude Code

### As a plugin (recommended)

In Claude Code, run:

```text
/plugin marketplace add DynAax-AB/dynaax-d365fo-performance-analyzer
/plugin install d365fo-performance-analyzer@d365fo-performance-analyzer
```

Restart Claude Code if the skill doesn't show straight away.

Then open the folder that holds your export in Claude Code and ask, for
example: *"Why has our nightly receipt posting been slower since the
middle of November? The export is in runs.csv."* Claude runs the profile
script with Python and explains the result. It doesn't change any files.

### By copying the folder

Copy the `skills/performance-analyzer` folder to one of these places:

- `~/.claude/skills/` to use it in every project, or
- `.claude/skills/` inside a project folder to use it in that project only.

On Windows, `~` is your user folder, for example `C:\Users\you\.claude\skills\`.

The script needs Python 3.9 or later. Nothing else to install.

---

## Microsoft Copilot Studio

Copilot Studio can [upload skill files](https://learn.microsoft.com/en-us/microsoft-copilot-studio/agents-experience/skills-add-existing) directly on agents built with
the Microsoft Copilot harness. Using these agents can consume Copilot Credits.

<!-- REVIEW: check whether a Copilot Studio agent can run the bundled Python script, or only read it. If it can't run it, the agent should compute the numbers with its own code interpreter or ask the user to run the script and paste the output. -->

The zip on the Releases page is built for Claude, with the skill inside a folder.
For Copilot Studio, make a zip with `SKILL.md` at the top level. From the
repository folder on macOS or Linux:

```bash
mkdir -p dist && cd skills/performance-analyzer && zip -r ../../dist/performance-analyzer-copilot.zip . -x test-questions.md
```

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force dist | Out-Null
$files = Get-ChildItem skills\performance-analyzer -Exclude test-questions.md
Compress-Archive -Path $files.FullName -DestinationPath dist\performance-analyzer-copilot.zip -Force
```

Then add the skill to your agent:

1. Open your agent in Copilot Studio and select the **Build** tab.
2. In the components panel, select **Skills**.
3. In **Add skill**, select **Upload a skill**, then upload the zip.
4. Test in the **Preview** tab with the questions in `test-questions.md` and the
   files in `samples/`.

### If your agent doesn't show Skills

Older agents can use the same files as knowledge:

1. In Copilot Studio, open the agent.
2. Under **Knowledge**, choose **Add knowledge > Files** and upload:
   - `SKILL.md` (rename it `performance-analyzer.md`), and
   - every file in the `references/` folder.
   If your tenant doesn't accept `.md` files, rename them to `.txt`.
3. Paste the text below into the agent's **Instructions**.
4. Test with the questions in `test-questions.md`.

Knowledge files can't run the profile script. Run it yourself and paste the
output into the chat:

```bash
python3 skills/performance-analyzer/scripts/profile_telemetry.py runs.csv
```

Instructions to paste:

```text
You explain why a process, form, batch job or integration in Dynamics 365
Finance and Supply Chain Management is slow, using only the evidence the
user supplies.

Follow the performance-analyzer guide in your knowledge files. First settle
whether it is growth (total time rising, time per record flat) or a
slowdown (time per record rising), and find the date time per record
changed. Then say where the time goes, rank hypotheses marked VERIFIED,
HYPOTHESIS or MISSING EVIDENCE, say what to capture next, and split
recommendations into measure first, low-risk tuning, needs development and
needs Microsoft support.

State only numbers that are in the evidence or computed from it. Treat
correlation as a hypothesis, not a cause. Never recommend turning off
throttling, service protection or security, and never suggest changing
production without a sandbox test.
```

---

## Other AI assistants

Any assistant that accepts custom instructions or uploaded documents can use the
skill as knowledge: upload the `SKILL.md` and `references/` files as documents,
and paste the instructions above. If it can run Python, give it the script
too; if not, run the script yourself and paste the output.

---

## Updating

When a new version is released, upload the new zip (Claude), pull the plugin
update (Claude Code: `/plugin marketplace update`), or use **Replace** on the
uploaded skill (Copilot Studio).
