# Contributing to UniMM

Start with the [protocol](docs/protocol.md) and [security model](docs/security.md).
Use an isolated branch and a short commit for each reviewable change. Keep
runtime and test code compatible with Python 3.11+ using only the standard
library. Do not commit generated spaces, handoffs, credentials or machine paths.

## Check a change

Run the same commands as [CI](.github/workflows/tests.yml) from the repository root.

```sh
python -m unimm --help
python -m unittest discover -s tests -v
```

The suite uses temporary directories and invented records. It launches actual
CLI and stdio processes and runs the documented walkthrough in both languages.
On Windows, use a UTF-8 capable terminal and quote paths with spaces. For a
manual check, choose a new directory and follow the [quick start](README.md).

- Add a failing regression test for a behavior change. Check outputs and file
  state, particularly on refused actions.
- Use no live account, production memory or real credential in a fixture.
  Construct obviously fake scanner examples in tests and avoid echoing them.
- Keep the JSON schemas, runtime validation, adapters and both READMEs in sync.
  Document incompatible changes and migration requirements.
- Preserve the reviewer boundary. New tools need a clear scope, explicit
  approval semantics and tests for accidental disclosure.
- State exactly which environments you tested. A workflow file or a launch
  template alone is no evidence of a completed external integration.

Use the [security policy](SECURITY.md) for private reports.
