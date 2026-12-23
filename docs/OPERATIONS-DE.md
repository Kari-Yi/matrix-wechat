# Betrieb

Neue WeChat-Sprachnachrichten erhalten eine Matrix-Sprachmarkierung sowie bei erfolgreicher Analyse Dauer und Wellenform. Die Darstellung hängt vom Client ab. Bereits zugestellte Audiodateien bleiben unverändert.

**[English](OPERATIONS-EN.md) · [Deutsch](OPERATIONS-DE.md) · [简体中文](OPERATIONS-ZH-CN.md) · [繁體中文](OPERATIONS-ZH-TW.md)**

## Profilbilder von Geschäftskonten

Für offizielle Konten (`gh_`) und WeCom-Kontakte (`@openim`) bevorzugt der
Agent bei der Datenbankabfrage ein lokales Vorschaubild aus WeChat. Fehlt es,
verwendet er die verfügbare Bild-URL. Nach dem Update im Botraum
`sync contacts --contact-avatars` senden. Das aktualisiert alle Kontakte.
Bei fehlendem Bild bis zu fünf Minuten auf den Ablauf des Agent-Caches warten
und erneut synchronisieren. Ohne lokale Bilddaten oder erreichbare URL kann
die Bridge kein Bild übernehmen.

## Zustandsprüfung

Im nativen Einzelhost-Container ist die automatische Wiederherstellung
standardmäßig aktiv. Bleiben mindestens drei aufeinanderfolgende
WeChatFerry-Statusabfragen über mindestens 60 Sekunden ohne Antwort,
beendet sich der Agent mit Code 75. Docker startet mit `restart: unless-stopped`
den Agenten einschließlich Wine und WeChat neu. Die Bridge läuft weiter.
Eine gültige Antwort, auch „abgemeldet“, oder eine Abfragepause über drei
Minuten unterbricht die Fehlerfolge. Ohne Statusabfragen erfolgt kein Neustart.

Die Datei `.hook-restart` im persistenten Agent-Arbeitsverzeichnis verhindert
Neustartschleifen. Der Agent entfernt sie frühestens nach 30 Minuten und erst
nach mindestens zwei Minuten gültiger Antworten. Kann er die Sperre nicht
anlegen, startet er nicht automatisch neu. Bei `Hook restart suppressed`
die Agent-Logs prüfen. Nach einem Neustart kann WeChat eine Handybestätigung
verlangen. Zum Abschalten `hook_recovery: false` in `agent-config.yaml`
setzen und den Agenten neu starten.

Meldet `ping` einen unbekannten Anmeldestatus, konnte die Bridge den Status
nicht abrufen. Vor einem Agent-Neustart die Logs beider Dienste sichern.
Nach Wiederherstellung der Verbindung erneut `ping` senden. Bei bestätigter
Abmeldung mit `login` fortfahren.

1. Beide Container auf Laufzeit und Neustartschleifen prüfen.
2. Aktuelle Logs auf WebSocket-, WCF- oder Loginfehler kontrollieren.
3. Im Botraum `!wechat ping` ausführen.
4. Nach einem Neustart je eine Testnachricht in beide Richtungen senden.

Laufende Prozesse allein beweisen weder eine gültige WeChat-Sitzung noch einen
funktionierenden Empfangskanal.

```sh
docker compose ps
docker compose logs --tail=100 matrix-wechat agent
docker inspect -f 'status={{.State.Status}} restarts={{.RestartCount}}' CONTAINER
```

## Anmeldung wiederherstellen

Bei einem Logout `!wechat login` ausführen. Der Agent setzt ein gespeichertes
Konto fort und weist bei Bedarf auf die Bestätigung am Handy hin. Für eine
frische Sitzung sendet der Bot einen QR-Code in Matrix. Die nur lokal gebundene
noVNC-Konsole ist ein Rückfallweg, falls der automatische Ablauf scheitert oder
der Client manuelle Reparatur benötigt. Sie wird mit
`docker compose --profile recovery up -d recovery` nur bei Bedarf gestartet
und danach wieder gestoppt.

## Rückfall der Agent-Laufzeit

Native Linux-Python ist der Standard (`AGENT_RUNTIME=native`). Betrifft eine
Regression nur diese Laufzeit, `AGENT_RUNTIME=windows` in `.env` setzen und nur
den Agenten neu erstellen. Das Wine-Volume nicht entfernen. Danach WCF-Start,
`!wechat ping`, QR-/Smartphone-Bestätigung und je eine Nachricht in beide
Richtungen prüfen.

## Updates und Rückfall

1. Ausgangszustand sichern und Image-IDs festhalten.
2. Automatische und isolierte Integrationstests ausführen.
3. Kandidaten-Images bauen, ohne Volumes zu löschen.
4. Jeweils nur einen Dienst ersetzen.
5. Login, Text, Medien und Datenerhalt prüfen; bei Fehlern zurückrollen.

WeChat und WeChatFerry nie unabhängig voneinander aktualisieren.

## Sicherung

Beide Container stoppen und `data/bridge`, `data/agent`, `agent-config.yaml`
sowie das benannte Wine-Volume sichern. Das Backup enthält Tokens, Nachrichten
und Kontodaten. Verschlüsseln, Zugriff begrenzen und die Wiederherstellung auf
einem isolierten Host testen.

## Sicherheit

- Appservice-Port auf das Homeserver-Netz begrenzen;
- WCF, Agent-WebSocket, VNC und noVNC nicht öffentlich freigeben;
- Appservice-Tokens, Agent-Secrets und Wine-Daten schützen;
- eigenes WeChat-Konto verwenden und Massennachrichten vermeiden.

## Matrix-Verschlüsselung

Für neue Portal- und Boträume müssen `bridge.encryption.allow` und
`bridge.encryption.default` gemeinsam aktiviert sein. Die Konfiguration wird
abgelehnt, wenn `default` oder `require` ohne `allow` gesetzt ist.

Die Verschlüsselung schützt die Matrix-Strecke bis zur Bridge. Auf der Bridge
werden Nachrichten entschlüsselt, weil sie für WeChat umgesetzt werden müssen.
Die Bridge-Datenbank und ihre Kryptoschlüssel sind deshalb gemeinsam zu sichern.

Mit `bridge.migrate_existing_to_encryption: true` werden bekannte Bot-, Einzel-
und Gruppenräume beim Start migriert. In privaten Portalen tritt der Bridge-Bot
vorher bei. Erst nach einem erfolgreichen `m.room.encryption`-Ereignis wird der
Raum in der Datenbank als verschlüsselt markiert. Die Migration ist wiederholbar
und protokolliert Fehler pro Raum. Ein einmal gesetztes Verschlüsselungsereignis
kann nicht wieder entfernt werden.

Bei einer bestehenden Single-Host-Installation aktiviert
`deploy/single-host/enable-encryption.py` die Unterstützung und den Standard für
neu erstellte und bestehende Räume. Das Werkzeug legt daneben einmalig
`config.yaml.before-e2ee` an, schreibt atomar und verändert keine Matrix-Räume.
