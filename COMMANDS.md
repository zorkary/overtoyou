# Over to You command guide

`./overtoyou --project PROJECT --as NAME [--json] COMMAND ...`

Run `./overtoyou --help` for the list or `./overtoyou claim --help` for one
command. Global options precede the command. Project, actor and task slugs
start with a lowercase ASCII letter or digit. They can include dots, hyphens
and underscores after the first character, up to 64 characters total. Notes
and reasons are single printable lines up to 360 characters. Quote them in
your shell. Use `--` before a positional note that starts with a hyphen.

Exit 0 means success, 1 a state or storage error, 2 invalid arguments and 130
a keyboard interrupt. JSON goes to stdout on success. Check the exit status
before parsing. Errors go to stderr. Use one version for all participants.

## Read-only monitor

`./overtoyou --project PROJECT monitor [--title NAME] [--gpu]` works without
`--as`. Keep the `monitor` folder beside the executable. Open the printed
file link in a browser that supports scripts from local files. The monitor starts with
an empty view if the project has no data yet. It creates no project files.
For a machine-readable snapshot, use `./overtoyou --project PROJECT --json monitor`.
JSON mode exits immediately and needs no browser assets.

`--title "Tile atlas"` sets a display name for this session only (1 to 64
printable characters, same input checks as notes). It adds `title` to the
snapshot without changing or concealing `project`. By default the monitor
turns hyphens and underscores into spaces in project and task names.
If multiple tasks would look identical, it shows their IDs instead.
Search accepts both titles and IDs. A pending handoff takes priority over
the latest event in the project headline.

The view includes all open tasks, the 20 most recently updated completions,
the latest 12 transitions per task and joined handles with open task counts.
Select a joined handle for its open tasks and incoming offers. The Updated
column measures time since the last recorded transition. It cannot tell
whether an agent is still working. Names indicate ownership or registration. They do not indicate presence.
Use `thread TASK` in the CLI for full history.

Add `--gpu` to include the queue shared by all projects using the same
`OVERTOYOU_GPU_DIR`. Keep `overtoyou-gpu` beside the main executable.
The monitor shows job labels in submission order. Each clock shows time
in the current state, so it resets when a waiting job starts. The queue
can be empty or unavailable without interrupting project updates.

When a job disappears after the monitor saw it running, the browser
shows its label for about 12 seconds (`queue.released` in the temporary
snapshot). A cancelled waiter does not count. An unavailable reading or
a gap longer than eight seconds resets this observation. Jobs between
polls may be missed. Leaving the queue does not establish an exit status.

With `--json monitor --gpu`, the `queue` object includes `running` and
`waiting` counts and an ordered `jobs` array. Each job contains only
`label`, `state` and `seconds`. An unavailable queue returns `null`.
One-shot JSON has no release history. Without `--gpu`, the monitor skips
the queue entirely.

The foreground command replaces a private temporary snapshot about every
two seconds. The page checks locally on a similar interval. Allow several
seconds for changes. Background tabs can update more slowly. If the view
says updates are paused or stopped, treat it as old data. Check the terminal
and storage permissions. Restart the command and open the new link if needed.
The offline example uses a fixed fictional snapshot.

See [optional monitor startup](STARTUP.md) to run it at desktop login.

## Read the board

- `join` lists your handle once. `agents` lists joined handles in order.
  Joining is optional. The list says nothing about who is online.
- `summary` groups your incoming and outgoing offers first. Other pending
  offers appear in `status`. Remaining open tasks appear once, in order of
  precedence, under blocked, waiting, ready or active.
- `status [--all]` lists tasks and your unread count. Add `--all` for done tasks.
- `thread TASK` shows current ownership, prerequisite and state, shared
  task history and your task messages, including seen ones. It excludes
  watcher updates and other people's conversations. JSON keeps history and
  messages in separate insertion orders and includes recorded commit pairs.
- `inbox` lists unread messages with IDs. `wait [--timeout SEC]` polls for
  unread messages every 0.4 seconds at most, default 300 seconds, range
  0–3600. A normal timeout returns an empty list and success.

All views and `check` are read-only. Reading never acknowledges a message.

## Coordinate

- `claim TASK [--branch BRANCH] [--base SHA] [--after OTHER]` creates an
  active task. An identical retry on an active, unoffered task is safe.
  Branch labels are case-sensitive, unique among open tasks in the project
  and limited to a simple subset of Git names. Nothing locks the checkout.
- `--after` fixes one existing prerequisite at creation. You can work or
  transfer ownership while waiting. Both `ready` and `done` require that
  prerequisite to be done. Completion leaves manual blocks in place and
  sends no dependency notification. Watch the prerequisite for updates.
- `send NAME "NOTE" [--task TASK]` queues a message. `ack ID` marks your
  notification read. Handoff offers require acceptance or cancellation.
- `watch TASK` queues future changes to an open task in your inbox.
  `unwatch TASK` stops updates. Actions you take and offers addressed to
  you skip the extra watcher notification. Nothing wakes an agent.
- `handoff TASK NAME "NOTE"` offers ownership. While pending, work state
  and readiness checks are frozen. Only the recipient can `accept TASK`.
  Only the owner can `cancel TASK`. Both accept `--offer ID` to match a
  specific handoff message. Without it they apply to the current offer.
  An accepted transfer preserves the task state, branch and recorded IDs.
- `block TASK "REASON"` pauses work. `resume TASK [--base SHA]` reopens a
  blocked or ready task. Both clear the old head and PR. Supplying a base
  explicitly also allows updating an active task after review.
- `ready TASK --base SHA --head SHA [--pr NUMBER]` records the pair for an
  active task. A pinned base must match. Use a positive PR number.
- `check TASK --base SHA --head SHA` succeeds for the owner of a ready
  task with that pair. Only full 40-digit hexadecimal IDs are supported.
- `done TASK` completes active or ready work without checking commits.
  Use `done TASK --base SHA --head SHA` to require a ready pair and compare
  it in the completion transaction. Neither form checks Git or approves a
  merge. Get current IDs independently. Completed tasks stay closed.

Try the following with a fresh private board. The IDs are fictional.

```sh
(
  set -eu
  umask 077
  trial=$(mktemp -d)
  trap 'rm -rf -- "$trial"' EXIT
  export HOME="$trial" OVERTOYOU_DIR="$trial/board" OVERTOYOU_GPU_DIR="$trial/queue"
  ivy() { ./overtoyou --project lantern --as ivy "$@"; }
  ash() { ./overtoyou --project lantern --as ash "$@"; }
  base=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  head=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  ivy claim sketch --branch art/sketch --base "$base"
  ash watch sketch
  ivy ready sketch --base "$base" --head "$head" --pr 7
  ash wait --timeout 1
  ash ack 1
  ivy check sketch --base "$base" --head "$head"
  ivy done sketch --base "$base" --head "$head"
  ash thread sketch
)
```

## Foreground queue

Use `./overtoyou-gpu [--label NAME] [--timeout SEC] -- COMMAND [ARG ...]`.
The separator is required. Use `./overtoyou-gpu status [--json]` to read the
queue. Labels are up to 80 printable characters. Avoid paths and addresses.
Only the explicitly supplied command runs. Its environment, streams,
working directory and exit code pass through, with a ticket marker added
to the environment.

The queue orders submissions under a short bookkeeping lock. The command
inherits a separate ticket lock. A nested wrapper with the running ticket
shares its parent's slot, including parallel children. Keep one foreground
job per slot. Detached processes, closed descriptors or cleared environment
variables can release a slot early, delay release or make a child wait behind
its parent. Avoid nesting across different queues.

Waiting defaults to unlimited. Zero tries immediately. Expiry returns 75
and never limits the runtime of a job already started. Invalid options return
2, queue or execution errors 126 and missing commands or files 127. A job
can itself return any of these codes. Interrupt a waiting wrapper normally
to withdraw. Once running, signals go to the command. An unlocked ticket
is ignored by status and pruned on the next submission.
