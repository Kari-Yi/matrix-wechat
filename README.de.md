# matrix-wechat

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

Eine gepflegte Matrix–WeChat-Puppeting-Bridge auf Basis von
[mautrix-go](https://github.com/mautrix/go) und
[WeChatFerry](https://github.com/lich0821/WeChatFerry).

Die unterstützte Bereitstellung führt den Go-Appservice und einen geteilten
Linux-/Wine-Agenten auf einem x86_64-Linux-Host aus. Python läuft standardmäßig
nativ unter Linux; Wine bleibt nur für WeChat 3.9.12.51 und den Hook von
WeChatFerry 39.5.2 erforderlich.

## Funktionen

- Textnachrichten zwischen Matrix und WeChat
- Matrix → WeChat: Bilder, Sticker, Dateien und kompatible Medien-Fallbacks
- WeChat → Matrix: Bilder, Sticker, Videos, Dateien, Sprachnachrichten,
  Antworten, Standorte und Widerrufe
- Direkt- und Gruppenportale mit synchronisierten Namen und Avataren
- Anmeldung über den Matrix-Bot mit QR-Code oder Bestätigung eines gemerkten
  Kontos am Smartphone
- automatische Erstinstallation von WeChat im persistenten Wine-Volume
- automatische Wiederverbindung des Agenten nach einem reinen Bridge-Neustart
- persistente Daten für Bridge, Agent und Wine

Die Linux/Wine-Bereitstellung wurde mit Text und Medien in beiden Richtungen
getestet. Die genauen Nachweise und noch offenen Prüfungen stehen in
[`deploy/single-host/VALIDATION.md`](deploy/single-host/VALIDATION.md). Die
detaillierte Kompatibilitätsmatrix befindet sich in
[`docs/FEATURES-DE.md`](docs/FEATURES-DE.md).

## Architektur

```text
Matrix-Homeserver
    │ Appservice-HTTP
matrix-wechat-Bridge (Docker)
    │ authentifizierter interner WebSocket
nativer Linux-Python-Agent + WeChatFerry/WeChat 3.9.12.51 (Wine/Docker)
```

Die Schnittstellen von WeChatFerry und Appservice müssen in vertrauenswürdigen
Netzen bleiben. Die Single-Host-Bereitstellung veröffentlicht weder WCF- noch
Agent-WebSocket-Ports.

## Bereitstellung

Verwende [`deploy/single-host/README.de.md`](deploy/single-host/README.de.md)
mit einem bestehenden Homeserver. Kurzfassung:

1. Konfiguration erzeugen, den Hinweis des gebündelten SDK einmalig bestätigen
   und die Images bauen;
2. den erzeugten Appservice am Homeserver registrieren;
3. beide Container starten;
4. `@wechatbot:<server>` anschreiben und `!wechat login` ausführen;
5. das gemerkte Konto am Smartphone bestätigen oder den in Matrix angezeigten
   QR-Code scannen, wenn WeChat eine neue Anmeldung verlangt;
6. Text und Medien in beiden Richtungen prüfen.

noVNC ist über einen optionalen, an Loopback gebundenen Recovery-Container
verfügbar. Es gehört nicht zum normalen Agent-Image und wird für Installation
und Anmeldung nicht benötigt.
`AGENT_RUNTIME=windows` dient nur als Kompatibilitäts-Rückfall; standardmäßig
wird die schlankere native Linux-Python-Laufzeit verwendet.

## Entwicklung

```sh
CGO_ENABLED=1 go test -tags goolm ./...
python -m unittest discover -s agent-python/tests -v
python -m unittest discover -s deploy/single-host -p 'test_*.py' -v
```

WeChat und WeChatFerry dürfen nicht unabhängig voneinander aktualisiert werden,
da ihre Binärschnittstellen versionsabhängig sind.

## Daten und Geheimnisse

Bridge-Konfiguration, Appservice-Token, Matrix-Zugriffstoken, Agent-Geheimnisse,
heruntergeladene Installationsdateien und Wine-Profildaten dürfen nie committet
werden. Sichere bei gestoppten Containern `data/bridge`, `data/agent`,
`agent-config.yaml` und das Wine-Volume.

## Einschränkungen und Risiken

- Dies ist eine inoffizielle Hook-basierte Integration, die gegen WeChat-Regeln
  verstoßen kann. Verwende ein eigenes Konto und vermeide Massen- oder
  automatisierte Nachrichten.
- Ein Neustart von Host oder Agent kann einen neuen QR-Scan oder eine
  Smartphone-Bestätigung erfordern.
- Gruppenverhalten, Widerrufe und Double Puppeting benötigen noch breitere
  Live-Tests.
- Die vollständige Wiederherstellung des Wine-Volumes sollte auf jedem
  Produktivhost getestet werden.

Das Projekt ist nicht mit Tencent oder WeChat verbunden und übernimmt keine
Gewährleistung. Der proprietäre WeChat-Client wird nicht weiterverteilt; das
Bereitstellungsskript lädt die festgelegte Version aus dem passenden
Upstream-Release.

## Weitere Dokumentation

- [`docs/OPERATIONS-DE.md`](docs/OPERATIONS-DE.md)
- [`docs/FEATURES-DE.md`](docs/FEATURES-DE.md)
- [`CONTRIBUTING.md`](CONTRIBUTING.md)
- [`ROADMAP.md`](ROADMAP.md)

Lizenz: AGPL-3.0, entsprechend der Upstream-Bridge.
