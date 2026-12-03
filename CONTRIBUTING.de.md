# Mitwirken

**[English](CONTRIBUTING.md) · [Deutsch](CONTRIBUTING.de.md) · [简体中文](CONTRIBUTING.zh-CN.md) · [繁體中文](CONTRIBUTING.zh-TW.md)**

Dieses Repository ist ein gepflegter Fork von
[`duo/matrix-wechat`](https://github.com/duo/matrix-wechat).

## Entwicklung

| Teil | Voraussetzungen |
|---|---|
| Bridge | Go 1.26+, CGO und ein C-Compiler |
| Agent | Python 3.12 und `agent-python/requirements.txt` |
| Bereitstellung | Docker Engine mit Compose v2 auf x86_64 Linux |

Vor einer Änderung die passenden Prüfungen ausführen:

```sh
CGO_ENABLED=1 go test -tags goolm ./...
python -m unittest discover -s agent-python/tests -v
python -m unittest discover -s deploy/single-host -p 'test_*.py' -v
```

## Änderungen und Commits

- Einen kurzen imperativen Betreff verwenden, der das Ergebnis beschreibt.
- Commits klein genug für eine Prüfung halten, aber Code, Tests und Dokumentation
  zusammenfassen, wenn sie eine zusammengehörige Änderung bilden.
- Keine generierten Konfigurationen, Token, Wine-Profile, heruntergeladenen
  Installationsdateien, Testkonten oder privaten Betriebsnotizen committen.
- Öffentliche Dokumentation aktualisieren, wenn sich Verhalten, Anforderungen
  oder Einschränkungen ändern.

Conventional-Commit-Präfixe sind erlaubt, aber nicht vorgeschrieben. Signierte
Commits sind willkommen; Mitwirkende wählen und schützen ihre Schlüssel selbst.

Für größere Änderungen einen Pull Request verwenden, die betroffene
Bereitstellung beschreiben und die ausgeführten Prüfungen nennen.
