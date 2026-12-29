# Working on Somi

Codex owns architecture, task breakdown, performance, security, integration,
review and final verification. Keep the user's changes intact. Leave edits
unstaged. Only stage, commit or push when the user explicitly requests it.

## DeepSeek delegation

When acting as Codex, automatically delegate suitable independent implementation
tasks to DeepSeek Harness when available. Good candidates include standalone
text utilities and synthetic test cases. Keep tightly coupled changes, model
configuration, credentials, microphone data and final integration local.

1. Define a small contract and acceptance checks. Use a fresh empty scratch
   directory outside the checkout as the CLI working directory. Use generic
   requirements and synthetic examples. DeepSeek is an external service and
   calls can incur charges. Do not send private source, tests, logs, recordings,
   transcripts, keys or config. Respect user restrictions on external tools.
2. Supply the task on stdin to the following command. Ask for specific output
   files and prohibit recursive delegation, Git operations, dependency installs
   and access outside the scratch directory. Never grant extra directories.

   On Windows, Harness writes to `%USERPROFILE%\.dsh\profiles\headless\cordis.yml`
   at startup. In Codex workspace-write mode, request approval with
   `sandbox_permissions: require_escalated` for the single command that creates
   a fresh temporary directory, changes into it and runs the CLI below.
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
   Summarize delegated work, local review, tests and any unverified behavior.
