# Panda Clean

Ask `$panda-clean Clean cache` to see verified options for the current project.
Each numbered choice shows what it contains, where it lives, its size when
known and what will need rebuilding or downloading.

Reply with numbers such as `1, 3` to clear just those items, or `cancel`.
If nothing matches, specify a tool or directory. Shared caches can affect
other projects.

For a narrower preview, try `$panda-clean List Go build and test caches only`.
A preview leaves everything intact. A direct request such as
`$panda-clean Clear only the Go test cache` selects that target if the tool
can clear it independently. The result lists what changed and what was skipped.
