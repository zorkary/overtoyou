# Start the monitor at login (optional)

Nothing starts automatically by default. For occasional use, just run
[Watch live](README.md#watch-live).

## Make a private launcher

From a trusted, stable Over to You checkout, run `pwd -P` and
`python3 -c 'import sys; print(sys.executable)'` in your usual terminal.
Use those two absolute paths below for the checkout and Python 3.10+.
Replace `atlas` with the project your agents use.

Create a new plain-text file named `OverToYou.command` in your private,
local home folder, outside the checkout:

```sh
#!/bin/sh
exec "/path/to/python3" -I "/path/to/checkout/overtoyou" --project atlas monitor
```

Use the same OS account and storage as your agents. For default storage,
leave `OVERTOYOU_DIR` unset. For a custom board root, insert
`export OVERTOYOU_DIR="/path/to/board-root"` before `exec` using the same
absolute directory. Login sessions may not inherit your terminal settings.

Optional: append `--gpu` after `monitor` and match `OVERTOYOU_GPU_DIR` the
same way. This shows job labels **across projects** sharing that queue.
Keep the link private. Don't put notes in the launcher or log the session.

## Test before enabling

Stop any existing monitor for this project with **Ctrl+C**. In your
current terminal, run these lines in order:

```sh
chmod 700 "$HOME/OverToYou.command"
"$HOME/OverToYou.command"
```

Open the printed `file://` link. An unused project will be empty. From a
second terminal in the checkout, compare it with
`./overtoyou --project atlas --json monitor` using the same project and
storage settings. Changes should appear within a few seconds. Press
**Ctrl+C** in the first terminal and close the tab before continuing.

## Enable or undo

- **macOS:** In System Settings > General > Login Items (or Login Items
  & Extensions), add the `.command` file once under **Open at Login**.
  Add the launcher, not the temporary page or the example dashboard.
- **Linux:** If your desktop's Startup Applications offers **Run in
  terminal**, add the launcher by its full path and enable that option.
  Otherwise, start it manually.

At login, leave the monitor running in the foreground in its terminal.
Open the **new link each time**: the previous temporary URL expires.
Don't start a second copy. To undo, remove the startup entry, press
**Ctrl+C** in the monitor terminal and close the browser tab.
