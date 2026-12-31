# Working on Somi

Codex owns architecture, task breakdown, performance, security, integration,
review and final verification. Keep the user's changes intact. Leave edits
unstaged. Only stage, commit or push when the user explicitly requests it.

## Cost-aware DeepSeek delegation

Use GPT-6.2 Sol at medium reasoning and standard speed as the usual Codex
setting when available. Luna can handle straightforward tasks. Reserve Astra
for work that warrants deeper reasoning, such as difficult audio concurrency
or architecture and security reviews.

Delegate when a substantial, independent assignment is likely to save Codex
usage after specification, review, integration and corrections. Roughly
100–150 lines of implementation and focused tests is a starting heuristic.
A short interface and clear acceptance checks matter more than line count.
Keep small fixes, docs, simple utilities, tightly coupled changes, model
configuration, credentials, microphone handling and final integration local.

Use one Harness instance for an assignment and its tests. Run two or three
in parallel only when each independent assignment justifies delegation.
Give every instance its own fresh scratch directory outside the checkout.

### Selective sharing

DeepSeek processes requests in the cloud and calls can incur charges. Treat
everything in each scratch directory as shared with DeepSeek. Respect any
additional restrictions the user gives for the task.

- Prefer interface descriptions and synthetic examples. When needed, Codex
  may share selected Somi source files, excerpts and synthetic test examples.
  Inspect the exact content first, including comments and uncommitted edits.
  Copy only the minimum relevant, sanitized text as ordinary files.
- Never share secrets, credential stores, environment files, private config,
  personal preferences, saved history, transcripts, recordings, logs, model
  artifacts or Git metadata. Omit anything whose safety is uncertain.
- Never grant Harness access to the checkout or another agent's workspace.
  Do not use links, directory copies or repository archives.

### Workflow

1. Define each task's interface, expected outputs and acceptance checks.
   Prepare only the reviewed inputs above in its scratch directory.
2. For specification-only tasks, use
   `./scripts/Invoke-DeepSeekHarness.ps1 -Task '<reviewed specification>'`.
   It creates the scratch directory, supplies stdin and captures the raw
   output outside the scratch directory. For tasks with inspected, sanitized
   input files, prepare a fresh scratch directory manually and pass the task
   on stdin to the command below. Ask for specific output files and prohibit
   recursive delegation, Git operations, dependency installs, running
   generated code and access outside the scratch directory. Never grant extra
   directories.

   On Windows, Harness writes to `%USERPROFILE%\.dsh\profiles\headless\cordis.yml`
   at startup. In Codex workspace-write mode, request approval with
   `sandbox_permissions: require_escalated` for every Harness invocation,
   including through the runner.
   Keep the Harness flags unchanged. If approval is denied, work locally.

   ```text
   dsh headless --permission-mode workspace-write --approval-policy never --json -
   ```

3. Check the exit status, completion summary and expected files. Read only
   relevant log excerpts if more diagnosis is needed. Inspect generated code
   before executing it and integrate only the required changes. Allow at
   most one corrective retry if the savings still justify it. If approval
   fails or isolation is impractical, finish locally. Never bypass permission
   or approval failures.
4. Add focused tests and run the offline suite from the repository root on Windows
   using `.venv\Scripts\python.exe -m unittest discover -s tests -v`.
   Check `git diff --check` and `git status --short`, including new files.
   Summarize the instance count, inputs shared, production code and tests
   contributed, local review, test results and any unverified behavior.

Update [HANDOFF.md](HANDOFF.md) at major milestones so a fresh session can
resume with the current phase, test baseline and outstanding checks.
