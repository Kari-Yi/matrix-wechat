# WeChatFerry-Agent

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

Dieser Python-Agent verbindet die Go-Bridge mit WeChatFerry 39.5.2 und WeChat
3.9.12.51. Er ersetzt den veralteten ComWeChatRobot-Agenten des ursprünglichen
Projekts.

Die unterstützte Bereitstellung befindet sich unter
[`../deploy/single-host`](../deploy/single-host). Sie führt diesen Python-Agenten
standardmäßig nativ unter Linux aus, während WeChat und der WeChatFerry-Hook
unter Wine bleiben. Das persistente Volume enthält WeChat und sein Profil,
nicht die native Python-Umgebung. Mit `AGENT_RUNTIME=windows` steht ein
Kompatibilitäts-Rückfall bereit. Bei `!wechat login`
setzt der Agent ein gemerktes Konto fort und meldet eine erforderliche
Smartphone-Bestätigung. Für eine neue Sitzung fordert er die Anmeldedaten von
WeChatFerry an, rendert einen QR-Code als PNG und sendet ihn an Matrix.

## Direkte Entwicklung unter Windows

1. Die festgelegte WeChat-Version und 64-Bit-Python 3.12 installieren.
2. `requirements.txt` installieren.
3. `config.example.yaml` in eine von Git ignorierte lokale Konfiguration kopieren.
4. `python agent.py -c config.yaml` starten.
5. Im Matrix-Botraum `!wechat login` ausführen.

Das Linux-Image verwendet `requirements-native.txt` ohne die nur zur
Codegenerierung benötigten gRPC-Werkzeuge von WeChatFerry. Direkte
Windows-Entwicklung und der Rückfallmodus verwenden weiterhin `requirements.txt`.

## Tests

```sh
python -m unittest discover -s tests -v
```

## Einschränkungen

- Eine Agent-Instanz ist für einen Matrix-Benutzer und ein WeChat-Konto gedacht.
- Direkt in der WeChat-Oberfläche geschriebene Nachrichten werden wie andere
  Selbstechos gefiltert.
- Eingehende Shop-Sticker können auf ihr statisches Vorschaubild zurückfallen,
  wenn das vollständige CDN-Medium nicht verfügbar ist.
- Antworten an WeChat fallen auf Text, ausgehende Videos auf Dateien zurück.
- Gruppenverwaltung und Anwesenheit sind nicht implementiert.
- WeChatFerry ist versionsabhängig und Hook-basiert. Ein unabhängiges Upgrade
  kann den Agenten beschädigen oder das Konto gefährden.
