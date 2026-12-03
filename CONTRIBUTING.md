# Contributing

**[English](CONTRIBUTING.md) · [Deutsch](CONTRIBUTING.de.md) · [简体中文](CONTRIBUTING.zh-CN.md) · [繁體中文](CONTRIBUTING.zh-TW.md)**

This repository is a maintained fork of
[`duo/matrix-wechat`](https://github.com/duo/matrix-wechat).

## Development

| Part | Requirements |
|---|---|
| Bridge | Go 1.26+, CGO and a C compiler |
| Agent | Python 3.12 and `agent-python/requirements.txt` |
| Deployment | Docker Engine with Compose v2 on x86_64 Linux |

Run the relevant checks before submitting a change:

```sh
CGO_ENABLED=1 go test -tags goolm ./...
python -m unittest discover -s agent-python/tests -v
python -m unittest discover -s deploy/single-host -p 'test_*.py' -v
```

## Changes and commits

- Use a short imperative subject that describes the outcome.
- Keep commits small enough to review, but group code, tests and documentation
  when they implement one coherent change.
- Do not commit generated configuration, tokens, Wine profiles, downloaded
  installers, test accounts or private operating notes.
- Update the public documentation when behavior, requirements or limitations
  change.

Conventional-Commit prefixes are accepted but not required. Signed commits are
welcome, but contributors choose and protect their own signing keys.

Use a pull request for larger changes. Describe the affected deployment and the
checks that were run.
