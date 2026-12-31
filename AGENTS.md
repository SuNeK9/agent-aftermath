# agent-aftermath

A macOS command line tool that shows what an AI coding agent left behind outside its project.

## Commands

- `make format`: format the code and fix lint errors.
- `make -j3 check`: formatter, linter, types and tests. Must pass before every commit.

## Code

- Follow the `python-design-patterns` skill: simple functions, one purpose each, no early abstractions.
- Prefer an existing library over custom code, unless the standard library needs only a few lines.
- Write a docstring or a comment only for what the name and the code do not say: why, limits, surprises.
- Use full words for names. Pass flags by keyword.

## Safety

- Never store or print file content that looks secret.
- Never delete: move to the session's trash folder. Never remove packages or stop processes.
- A source that cannot be read is reported, never treated as empty.
- Tests use the temporary home folder from `tests/conftest.py`, never the real one.

## Commits

Small and logical, each with its tests. `tests/` mirrors the modules of `aftermath/`. The message says what changes for the user.
