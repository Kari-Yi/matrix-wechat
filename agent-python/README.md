# matrix-wechat-agent (WeChatFerry edition)

Neuer Agent für [matrix-wechat](https://github.com/duo/matrix-wechat). Ersetzt den
originalen `matrix-wechat-agent`, der auf dem DLL-Hook **ComWeChatRobot** für
**WeChat 3.7.0.30** basierte – Tencent blockiert Logins dieser alten Version
(siehe [Issue #28](https://github.com/duo/matrix-wechat/issues/28) und
[#37](https://github.com/duo/matrix-wechat/issues/37)).

Dieser Agent nutzt stattdessen **[WeChatFerry (wcferry)](https://github.com/lich0821/WeChatFerry)**
mit **WeChat 3.9.12.51** und spricht exakt dasselbe WebSocket-Protokoll zur
Bridge wie der Original-Agent – die Bridge selbst bleibt unverändert.

## Architektur

```
Synapse (Docker, Linux)  ⇄  matrix-wechat (Go-Bridge, Linux)  ⇄  dieser Agent (Windows)
                                                                   ▲
                                                              WeChat 3.9.12.51 (echter Client, GUI)
```

## Setup (Windows-VM / Windows-Rechner)

1. **WeChat 3.9.12.51** installieren (Setup liegt den WeChatFerry-Releases bei:
   `https://github.com/lich0821/WeChatFerry/releases/tag/v39.5.2`).
2. **Python 3.10+** installieren (64-bit).
3. Abhängigkeiten installieren:
   ```
   pip install -r requirements.txt
   ```
4. Config anlegen:
   ```
   copy config.example.yaml config.yaml
   # bridge.addr auf die Bridge zeigen lassen, secret anpassen
   ```
5. Agent starten:
   ```
   python agent.py -c config.yaml
   ```
   Der Agent injiziert wcferry in den laufenden WeChat-Client. **Wichtig:**
   WeChat vorher normal starten und dort **manuell einloggen** (am Client, nicht
   per QR im Matrix-Raum). QR-Login über die Bridge wird vom Agent bewusst mit
   einer Fehlermeldung beantwortet.
6. Auf der Matrix-Seite in den Bridge-Bot-Raum: `!wechat login` – ist WeChat
   am Client eingeloggt, erkennt die Bridge das (QR wird übersprungen) und
   meldet „Login successful". Der Login-Status wird ansonsten minütlich vom
   Agent geliefert.

### Als Dienst betreiben (empfohlen)

Mit [NSSM](https://nssm.cc/): `nssm install wechat-agent python agent.py -c config.yaml`
– Dienst unter dem Benutzer ausführen, der an der Desktop-Session angemeldet ist
(WeChat muss sichtbar laufen, die VM-Session darf nicht gesperrt/abgemeldet sein).

## Bekannte Einschränkungen (v1)

- Kein QR-Login über die Bridge (Login direkt am WeChat-Client).
- **Echo-Filter:** eigene Nachrichten (privat **und** Gruppe) werden nicht
  gespiegelt – wcferry hat kein `IsSendByPhone`-Flag wie der Original-Hook,
  ohne Filter käme jede Bridge-Nachricht als Duplikat-Puppet zurück.
  Nachrichten, die im WeChat-GUI getippt werden, erscheinen daher nicht in
  Matrix.
- Antworten (Reply) senden: wird als normaler Text gesendet.
- Videos senden: als Datei.
- Sprachnachrichten empfangen: als MP3 (wcferry `get_audio_msg`); die Bridge
  konvertiert zu Ogg (Fallback in `convertAudioToOgg`).
- Gruppenaktionen (Einladen/Entfernen) und Präsenz: nicht implementiert.
- **Single-User-Routing:** Ein WeChat-Konto → ein Matrix-Nutzer. Vom Agent
  gepushte Events gehen an den zuletzt aktiven Bridge-Nutzer (MXID aus den
  Bridge-Requests). Mehrere Matrix-Nutzer auf demselben WeChat-Konto sind
  damit nicht sauber trennbar.

## Kompatibilität

| Komponente | Version |
|---|---|
| wcferry | 39.5.x |
| WeChat | 3.9.12.51 |
| matrix-wechat | Fork mit mautrix-go v0.23.1 |

## Tests

`python -m unittest discover tests` – Protokoll-Roundtrip-Tests, laufen ohne
WeChat/wcferry.
