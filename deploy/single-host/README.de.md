# Linux-Single-Host-Deployment

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

Der optionale [Text-Nachholimport](../../agent-python/README.de.md#experimenteller-text-nachholimport) wird in `agent-config.yaml` eingerichtet und ist standardmäßig deaktiviert.

Dieses Deployment betreibt den Matrix-Appservice und einen geteilten
Linux-/Wine-WeChat-Agenten auf einem x86_64-Linux-Host. Python läuft
standardmäßig nativ unter Linux; nur der festgelegte WeChat-Client und der Hook
bleiben unter Wine. Der vorhandene Matrix-Homeserver bleibt bestehen.

## Voraussetzungen

- Docker Engine mit Compose v2
- Python 3 mit PyYAML, `curl`, `sha256sum`, `unzip` und `sudo`
- ausgehendes HTTPS für Abhängigkeiten und Homeserver
- TCP 17778 vom Homeserver erreichbar und auf dieses Netz begrenzt

## Vorbereiten

```sh
bash setup.sh example.org https://matrix.example.org \
  http://BRIDGE_LAN_IP:17778 @besitzer:example.org
```

Das Skript lädt die zueinander passenden WeChat-, WeChatFerry- und
Python-Dateien, zeigt den Haftungsausschluss des WeChatFerry-SDK für die
erforderliche einmalige Bestätigung, hält Prüfsummen fest, erzeugt Zugangsdaten
einmalig, baut beide Images und erstellt `data/bridge/registration.yaml`. Die
Bestätigung, generierte Dateien und Downloads bleiben lokal und werden nicht in
Git aufgenommen.

Die Registrierung auf dem Homeserver ablegen, ihren serverseitigen Pfad unter
`app_service_config_files` eintragen, die Homeserver-Konfiguration prüfen und
nur den Homeserver-Dienst neu starten. Niemals zwei Appservices mit demselben
Bot- oder Ghost-Namensraum registrieren.

## Start und Anmeldung

```sh
docker compose up -d
docker compose ps
```

Beim ersten Start installiert der Agent WeChat automatisch und unbeaufsichtigt
im dauerhaften Wine-Volume. Danach dem Bot `@wechatbot:example.org` vom
konfigurierten Besitzerkonto schreiben:

```text
!wechat login
```

Bei einem gespeicherten Konto betätigt der Agent den lokalen Anmeldeknopf und
der Bot fordert bei Bedarf zur Bestätigung am Handy auf. Nur bei einer frischen
Sitzung den vom Bot gesendeten QR-Code scannen. Danach `!wechat ping` sowie Text
und Medien in beide Richtungen prüfen.

`AGENT_RUNTIME=native` ist der Standard und vermeidet eine zweite
Python-Laufzeit unter Wine. Für einen Rückfall `AGENT_RUNTIME=windows` in
`.env` setzen und nur `agent` neu erstellen. Beide Modi verwenden dasselbe
persistente Wine-Volume; der Wechsel löscht das WeChat-Profil nicht.

Neue Installationen aktivieren Matrix-Ende-zu-Bridge-Verschlüsselung für neu
erstellte WeChat-Chats und Boträume. Die Bridge ist dabei der Endpunkt der
Matrix-Verschlüsselung und verarbeitet Nachrichten für die Weiterleitung an
WeChat im Klartext. Bei bestehenden Installationen migriert das ausdrücklich
gesetzte `bridge.migrate_existing_to_encryption` auch bekannte Bot-, Einzel- und
Gruppenräume. Das Hinzufügen von Matrix-Raumverschlüsselung ist dauerhaft und
sollte erst nach Sicherung und Funktionstest aktiviert werden.

noVNC läuft nur im optionalen Recovery-Container. Diesen bei Bedarf starten,
über SSH tunneln und `http://127.0.0.1:6080/vnc.html` öffnen:

```sh
docker compose --profile recovery up -d recovery
ssh -L 6080:127.0.0.1:6080 BENUTZER@BRIDGE_LAN_IP
```

Die Ports 5900 und 6080 niemals öffentlich freigeben.
Danach mit `docker compose --profile recovery stop recovery` wieder stoppen.

## Betrieb und Sicherung

```sh
docker compose logs --tail=100 -f
docker compose restart matrix-wechat
docker compose restart agent
docker compose down
```

Nur den betroffenen Dienst ersetzen. `docker compose down -v` löscht das
Wine-Profil und gehört nicht in den normalen Betrieb. Bei gestoppten Containern
`data/bridge`, `data/agent`, `agent-config.yaml` und das benannte Wine-Volume
sichern, geschützt aufbewahren und die Wiederherstellung testen.

Veröffentlicht wird nur der Appservice-HTTP-Port. Agent-WebSocket und WCF bleiben
im Compose-Netz. Den Appservice-Port an die LAN-Adresse des Bridge-Hosts binden
oder gleichwertig per Firewall begrenzen.

Siehe [`VALIDATION.md`](VALIDATION.md) und
[`../../docs/OPERATIONS-DE.md`](../../docs/OPERATIONS-DE.md).
