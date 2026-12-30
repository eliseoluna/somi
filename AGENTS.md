# Working on Somi

Codex owns architecture, task breakdown, performance, security, integration,
review and final verification. Keep the user's changes intact. Leave edits
unstaged. Only stage, commit or push when the user explicitly requests it.

## DeepSeek delegation

When acting as Codex, automatically delegate independent production code and
tests to DeepSeek Harness when available. Good candidates include preference
validators, text utilities and standalone tools. Use one instance for small
tasks and two or three in parallel when their outputs are independent. Give
each instance a distinct scope and its own fresh scratch directory outside
the checkout. Keep tightly coupled changes, model configuration, credentials,
microphone handling and final integration local.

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
2. Supply the task on stdin to the following command. Ask for specific output
   files and prohibit recursive delegation, Git operations, dependency installs,
   running generated code and access outside the scratch directory. Never
   grant extra directories.

   On Windows, Harness writes to `%USERPROFILE%\.dsh\profiles\headless\cordis.yml`
   at startup. In Codex workspace-write mode, request approval with
   `sandbox_permissions: require_escalated` for each command that changes into
   the prepared scratch directory and runs the CLI below.
   Keep the Harness flags unchanged. If approval is denied, work locally.

   ```text
   dsh headless --permission-mode workspace-write --approval-policy never --json -
   ```

3. Check the exit status, JSON events and actual output. Inspect generated code
   before executing it. Review and integrate only the required changes in Somi.
   If the CLI fails or a task cannot be safely isolated, do the work locally
   and report what happened. Never bypass permission or approval failures.
4. Add focused tests and run the offline suite from the repository root on Windows
   using `.venv\Scripts\python.exe -m unittest discover -s tests -v`.
   Check `git diff --check` and `git status --short`, including new files.
   Summarize the instance count, inputs shared, production code and tests
   contributed, local review, test results and any unverified behavior.
