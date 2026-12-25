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

Meldet `ping` den Fehler `RECEPTION_PENDING`, ist WeChat angemeldet, aber dem Agenten fehlt die Konto-ID oder er konnte den Empfang noch nicht aktivieren. Er versucht es automatisch erneut. Danach mit `ping` und einer neuen eingehenden Textnachricht prüfen.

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
  quotes: false
  images: false
  days: 7
  batch: 100
```

Danach nur den Agenten neu starten. Sobald WeChat angemeldet und der Agent einem
Matrix-Benutzer zugeordnet und verbunden ist, liest er über die bestehende
Hook-Verbindung lokale `MSG*.db`-Datenbanken. Importiert werden empfangene reine
Textnachrichten der letzten 7 Tage. `days` wird auf 1–30 und `batch` auf
1–200 Zeilen je Datenbank und Abfrageschritt begrenzt; zwischen Schritten liegen
mindestens 5 Sekunden. Gruppentexte benötigen einen erkennbaren Absenderpräfix.
Eigene gesendete Nachrichten, Videos, Sprachnachrichten und sonstige Nachrichtentypen
werden ausgelassen. Es erfolgt kein Abruf vom Handy oder aus der Cloud: Die
Nachrichten müssen bereits im Desktop-Profil gespeichert sein.

Mit `quotes: true` werden zusätzlich eingehende Antworten auf Textnachrichten
berücksichtigt (Typ 49, Untertyp 57). Der Agent liest XML aus `StrContent`
oder LZ4-Blöcke aus `CompressContent`. Zitate benötigen den Originaltext
und eine gültige Nachrichten-ID. Fehlt das Ziel in Matrix, kann die Antwort
als einfacher Text erscheinen. `quotes_parsed` zählt erkannte Antworten einschließlich
Cache-Treffern, `quotes_skipped` übersprungene Kandidaten. Bei fehlender
Untertyp-Spalte werden keine Zitate importiert.

Für `images: true` zuerst Bridge und Agent aktualisieren. Ältere Bridges
bestätigen Bilder nicht. Der Agent liest empfangene Fotos (Typ 3) bis 8 MiB,
wenn `BytesExtra` genau einen passenden Bildpfad im lokalen
`FileStorage/MsgAttach` des Kontos enthält. Gruppen erfordern einen eindeutigen
Absenderpräfix. Pro Schritt wird höchstens ein Foto übertragen. Der Agent
prüft vor dem Dateizugriff den Cache und entfernt die temporäre Kopie nach dem
Einlesen. Fehlende Dateien werden im Zeitfenster erneut geprüft. Bei
ausgefallenem Cache pausiert der Bildimport. Die Zähler `images_cached`,
`images_pushed` und `images_skipped` zeigen bestätigte, übertragene und
ausgelassene Bilder. Ein bereits zugeordnetes Matrix-Ereignis wird nicht ersetzt.

Im Agentenlog kennzeichnet `source=history type=text reply=True` eine nachgeholte
Zitatantwort, `source=live` eine Live-Übertragung. Diese Meldung bestätigt nur
den WebSocket-Versand. Prüfe in Element, ob die Antwort zum Original führt.

Fünf Minuten nach jedem Durchlauf prüft der Agent das Zeitfenster erneut auf
verspätete Nachrichten. Die Bridge bestätigt einen Text erst, wenn sie die
erfolgreiche Zuordnung zum Matrix-Ereignis in ihrer Datenbank findet. Das gilt
auch für Duplikate. Diese Datenbank unbedingt behalten. Ein Absturz zwischen
Matrix-Versand und Speicherung der Zuordnung kann weiterhin Duplikate erzeugen.

Der Agent überspringt bestätigte Nachrichten auch nach Neustarts. Im
Arbeitsverzeichnis speichert `backfill.sqlite3` die IDs von WeChat-Konto,
Matrix-Benutzer, Chat, Absender und Nachricht sowie Zeitstempel ohne Textinhalt.
Bei aktivem Import werden Einträge über 30 Tage stündlich entfernt.
Fehlen Bestätigungen (etwa bei älteren Bridges) oder ist der Cache nicht
verfügbar, wiederholt der Agent die Textübertragung im eingestellten Zeitfenster.
Auf den WeChat-Verlauf greift er nur lesend zu.

Die Originalzeitstempel bleiben erhalten. Matrix erhält jedoch neue Ereignisse,
die Benachrichtigungen auslösen können. Einfügen an der ursprünglichen Position
und eine globale Reihenfolge über alle Datenbanken werden nicht garantiert.
Zum Abschalten `enabled: false` setzen und den Agenten neu starten; bereits
importierte Ereignisse bleiben bestehen.

`Text history paused` nennt beim Wechsel des Wartegrunds die fehlende
Voraussetzung (Bridge-Verbindung, Matrix-Benutzer, WeChat-Anmeldung oder Konto-ID).
`Text history pass complete` zählt übersprungene bestätigte Einträge (`cached`)
und an die Bridge übertragene Einträge (`pushed`) einschließlich Fotos. Neue Bestätigungen erscheinen
getrennt als `Saved … history confirmations`. Ein Durchlauf ohne Übertragung
belegt nur dann einen Cache-Treffer, wenn `cached` größer als null ist.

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
