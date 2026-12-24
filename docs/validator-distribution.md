# Optional offline validator

The maintainer selected one self-contained runtime per platform on 2026-12-24.
An environment-only Python package would be smaller but would require a compatible
interpreter and package installation on the user's machine. The selected bundle
copies standalone CPython 3.12, pinned dependencies, the three schemas and the
same validation modules as the source checkout. Node-only installation stays unchanged.

Build on each target using a trusted relocatable python-build-standalone distribution
and the exact dependencies in validator/runtime.txt. Run the following from the suite
root with an empty staging home. Build inputs must already be installed for offline use.

```sh
python validator/build.py "$STAGING_HOME"
```

Install the resulting directory as a private real directory under
`~/.panda-suite/validators/<suite-version>/<platform>-<arch>`. Only install a trusted
artifact after verifying its provenance. Never install from a task workspace.
The CLI requires matching runtime metadata and uses the bundled interpreter in
isolated mode without site initialization, shell or environment-based module paths.
There is no PATH lookup or automatic download. Retire the exact versioned directory
after confirming no clients need it. Preserve the prior compatible pair for rollback.

Build targets are darwin-arm64 and linux-x64. Each target requires its own offline
relocation, package parity and license review before publication. A build on one
machine gives no evidence for another target. No binary is included in npm.

For offline parity tests point PANDA_VALIDATOR_BUILD at the directory printed by
the builder and run `node --test tests/validator.test.js tests/package.test.js`.
This variable supplies a test fixture only. The CLI always resolves its installed
component from the user's versioned validators directory.
