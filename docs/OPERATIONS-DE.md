# Betrieb

## Zustandsprüfung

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
der Client manuelle Reparatur benötigt.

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
