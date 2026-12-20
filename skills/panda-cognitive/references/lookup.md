# Read the reply

A synchronous status lookup can return just one word. That word is the
requested field, even when the underlying work is unfinished. After a
successful retry report it directly. Earlier timeouts are history.
On an explicit failure, ignore partial or cached data. Report what
failed, how many attempts ran and what remains unknown.
