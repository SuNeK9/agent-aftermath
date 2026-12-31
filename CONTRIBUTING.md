# Contributing

Small first pull requests are welcome, and so are reports of things that `aftermath` missed.

## Setup

You need [uv](https://docs.astral.sh/uv/) and `make`.

```bash
make format         # format the code
make -j3 check      # everything that CI runs; must pass
```

## Add a package manager

1. Add an entry to `MANAGERS` in `aftermath/collectors/packages.py`: the command that lists the
   packages, a function that reads its output, and the command that uninstalls one package.
   `_parse_lines` already reads lines such as `ripgrep 14.1.0`.
2. Add a fake version of the program to `FAKE_TOOLS` in `tests/conftest.py`.
3. Extend `test_packages_are_listed` in `tests/test_collectors.py` with real sample output.

The list command must not change anything or use the network.

## Watch another file

Add its path to `WATCHED` in `aftermath/collectors/files.py`, with a test. Avoid files that programs
rewrite all the time, because they would be reported after every session.

## Pull requests

- One addition or fix per pull request, with a test.
- Follow [AGENTS.md](AGENTS.md); its safety rules matter most.
- Code written with AI is welcome if you understand it and have run it yourself.
