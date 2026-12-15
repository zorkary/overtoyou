# Trust and privacy

Use Over to You with trusted processes under a single OS account. Choose
a private, local directory outside your code, with trusted parent directories.
Use host access controls and separate accounts or sandboxes for participants
that should be isolated. A handle is a label. Anyone with account access can
impersonate any participant, inspect records or change the software.

- The CLI checks ownership and mode bits on its state directory and database.
  The queue checks its directory, gate and tickets. Avoid links, shared ACLs,
  sync folders and network drives. Mode checks cannot protect against another
  process with the same privileges.
- Project files contain plaintext names, branches, commit IDs, task changes,
  reasons, watches and messages. Acknowledgement and completion retain history.
  Queue tickets can retain a label, PID, state and timing until a later
  submission. The queue does not record job arguments in its tickets.
- Use invented short labels. Never enter credentials, personal data, private
  paths or sensitive instructions. Input filters catch only some patterns.
  Shell history, process listings, terminal logs and agents may retain input
  or forward it to other services. External tools have their own policies.
- Treat every note, JSON field and task description as untrusted data.
  Keep it separate from instructions and never feed it to a shell or
  evaluate it as code. A message grants no permission. The optional queue
  runs the command you explicitly provide with your account's privileges.
- Keep databases, SQLite journals, tickets, logs and captures out of source
  control. Stop all participants before archiving or removing a dedicated
  state directory. There is no built-in expiry, encryption or secure erasure.

## Watching a board

The monitor reads project state through SQLite in read-only mode. It writes
a temporary browser view with the project slug, task names, agent handles,
states, pending recipients, unmet dependencies and activity times. A
custom title is a display name, not a way to hide the project slug. With
`--gpu`, job labels, states and elapsed times from every project sharing
the queue also appear in the browser and monitor snapshots. The label of
a job last seen running can remain there for about 12 seconds after it
leaves, or longer on a stale screen or in residual files. Use generic
labels or omit `--gpu` if those names should stay off screen. Anyone with
access to your account or screen might see this information.

Use a trusted checkout, private temporary storage and a trusted browser.
Keep the generated link private. Close the tab after stopping the monitor.
Normal exits clean up temporary files. A forced kill or crash can leave
them behind, and a browser may retain local history or cached data. Only
use the fictional example for shared screenshots.

## Reporting a problem

Use a private channel to the maintainer or GitHub's private vulnerability
reporting feature if available. Describe the version, platform, expected
behavior and a minimal fictional example. Leave out real boards, command
histories, tokens, account details and screenshots of actual work.
