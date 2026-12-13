# Contributing

Keep the two executables independent, standard-library only and usable from
a clean checkout. Include a focused regression test for behavior changes and
update the matching command examples.

From the checkout, run the tests with Python 3.10 or newer.

```sh
python3 -B -m unittest -v test_overtoyou test_overtoyou_gpu
```

The tests create private temporary directories, set isolated state and home
paths for subprocesses, and use short foreground commands. They require
neither a network connection nor GPU hardware. Use invented data only.
Run both shell walkthroughs in the README and command guide on fresh boards.

For monitor changes, use a fresh private board. Check that an empty view
updates through a claim, offer, acceptance and completion from another
terminal. Verify filters, focus retention, the stopped state and cleanup.
Compare the read-only example with live rendering. The only tracked
screenshot should show the fictional monitor with no browser chrome.

For sandbox changes, open the example directly from disk with networking
disabled. Check desktop and narrow phone layouts, Tab and Enter, invalid
and duplicate handles, a 64-character handle, accepting, requesting and
cancelling a handoff, queue navigation and reset. Verify that only local
assets load. The demo must stay independent of real state.

Before sharing, review the full diff including metadata. Exclude private
data, local state and captures. Identify the source and license of any
new material. See [SECURITY.md](SECURITY.md) for sensitive reports.
