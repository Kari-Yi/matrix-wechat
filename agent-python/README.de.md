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

## Experimenteller Text-Nachholimport

Der Import ist standardmäßig deaktiviert. In der Agent-Konfiguration (Einzelhost:
`deploy/single-host/agent-config.yaml`) ergänzen:

```yaml
backfill:
  enabled: true
  days: 7
  batch: 100
```

Danach nur den Agenten neu starten. Sobald WeChat angemeldet und der Agent einem
Matrix-Benutzer zugeordnet und verbunden ist, liest er über die bestehende
Hook-Verbindung lokale `MSG*.db`-Datenbanken. Importiert werden empfangene reine
Textnachrichten der letzten 7 Tage. `days` wird auf 1–30 und `batch` auf
1–200 Zeilen je Datenbank und Abfrageschritt begrenzt; zwischen Schritten liegen
mindestens 5 Sekunden. Gruppentexte benötigen einen erkennbaren Absenderpräfix.
Eigene gesendete Nachrichten, Medien, Zitatantworten und andere Nachrichtentypen
werden ausgelassen. Es erfolgt kein Abruf vom Handy oder aus der Cloud: Die
Nachrichten müssen bereits im Desktop-Profil gespeichert sein.

Nach einem vollständigen Durchlauf wird das Zeitfenster alle fünf Minuten
erneut geprüft, auch nach Neustarts. Damit werden verspätet synchronisierte
Nachrichten und fehlgeschlagene Zustellungen erneut versucht. Die Bridge
erkennt bereits gespeicherte Nachrichten anhand ihrer ursprünglichen IDs.
Ihre Datenbank muss erhalten bleiben, sonst geht diese Duplikaterkennung
verloren. Eine WebSocket-Übertragung bestätigt noch keine Matrix-Zustellung;
dies ist ein begrenzter Wiederholungsimport, keine Garantie exakt einmaliger
Zustellung. Abfragen sind ausschließlich lesend und verwenden die vorhandene,
serialisierte Hook-Verbindung.

Die Originalzeitstempel bleiben erhalten. Matrix erhält jedoch neue Ereignisse,
die Benachrichtigungen auslösen können. Einfügen an der ursprünglichen Position
und eine globale Reihenfolge über alle Datenbanken werden nicht garantiert.
Zum Abschalten `enabled: false` setzen und den Agenten neu starten; bereits
importierte Ereignisse bleiben bestehen. Logs melden `Text history pass complete`
oder `Text history scan failed`. SQL-Seitenwechsel, Wiederholungen und Filter
sind automatisiert getestet; der Test mit einem echten Profil steht noch aus.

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
