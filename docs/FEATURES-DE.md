# Funktionsumfang

**[English](FEATURES.md) · [Deutsch](FEATURES-DE.md) · [简体中文](FEATURES-ZH-CN.md) · [繁體中文](FEATURES-ZH-TW.md)**

Diese Matrix trennt implementiertes Verhalten von Live-Validierung. Sie hält
außerdem den Funktionsumfang der ursprünglichen ComWeChatRobot-Bridge sichtbar,
während der unterstützte Agent WeChatFerry verwendet.

Legende: **verifiziert** bedeutet einen protokollierten Live-Rundlauf,
**implementiert** eine automatisierte Regressionstest-Abdeckung und **Fallback**
eine kompatible, aber nicht native Darstellung.

## Matrix zu WeChat

| Funktion | Status | Hinweise |
|---|---|---|
| Text | verifiziert | Direktchats; Gruppenrouting ist implementiert. |
| Bild | verifiziert | Versand über die Bildoperation von WeChat. |
| Sticker | implementiert | Matrix-`m.sticker` verwendet die native WeChat-Stickeroperation. |
| Video | Fallback | Versand als Datei, weil WeChatFerry keine Video-Sendeoperation anbietet. Auch der ursprüngliche Agent leitete Videos über eine allgemeine Medienoperation weiter. |
| Audio | Fallback | Konvertierung in MP3 und Versand als Datei. |
| Datei | implementiert | Versand über die Dateioperation von WeChat. |
| Erwähnung | implementiert | Matrix-Erwähnungen werden WeChat-Gruppenmitgliedern zugeordnet. |
| Antwort | Fallback | Der referenzierte Absender wird erwähnt und die Antwort als Text gesendet. |
| Direkt- und Gruppenchats | implementiert | Portale unterstützen beide Chattypen. |

## WeChat zu Matrix

| Funktion | Status | Hinweise |
|---|---|---|
| Text | verifiziert | Einschließlich automatischer Portalerstellung beim Empfang. |
| Bild | verifiziert | Lokal XOR-verschleierte Bilder werden vor dem Upload dekodiert. |
| Sticker | implementiert | Zuerst wird das vollständige CDN-Medium verwendet, danach ein Vorschaubild; GIF, JPEG, PNG und WebP werden unterstützt. |
| Video | implementiert | Download und Upload als Matrix-Video. |
| Sprache | verifiziert | Nach erforderlicher Konvertierung Upload als Matrix-Audio. |
| Datei | verifiziert | Der heruntergeladene Dateiname bleibt nach Möglichkeit erhalten. |
| Erwähnung | implementiert | Erwähnungslisten aus Gruppen werden Matrix-Benutzern zugeordnet. |
| Antwort | implementiert | Zitatmetadaten werden in eine Matrix-Antwort umgesetzt. |
| Standort | implementiert | Koordinaten und Bezeichnungen werden in Matrix-Standortinhalte umgesetzt. |
| Widerruf | implementiert | Das passende Matrix-Ereignis wird bei aktivierter Redaction entfernt. |
| Direkt- und Gruppenchats | implementiert | Beide Portaltypen werden unterstützt. |
| Benutzermetadaten | verifiziert | Kontaktnamen und Avatare werden synchronisiert. |
| Gruppenmetadaten | implementiert | Namen und Avatare werden einschließlich zwischengespeicherter Gruppenavatare synchronisiert. Die gespeicherte Gruppenankündigung wird beim Anlegen als Raumthema übernommen; spätere Mitteilungen aktualisieren es. Namen und Avatare wurden live getestet, der Erstimport der Ankündigung bisher nur mit Unit-Tests. |

## Sitzung und Matrix-Integration

| Funktion | Status | Hinweise |
|---|---|---|
| QR-Anmeldung | verifiziert | Unterstützt auch die Smartphone-Bestätigung gemerkter Konten. |
| Automatische Portalerstellung | implementiert | Eingehende Privat- und Gruppennachrichten erstellen ihr Matrix-Portal bei Bedarf. |
| Verschlüsselung bis zur Bridge | verifiziert | Für neue Portale aktiv; bestehende Bridge-Räume können migriert werden. |
| Double Puppeting | implementiert | Vom Upstream erhalten; Live-Validierung mit aktuellem Synapse steht noch aus. |
| Kontakt-/Gruppensynchronisierung im Hintergrund | verifiziert | Metadaten bestehender Portale können ausdrücklich aktualisiert werden. |

Live-Nachweise und operative Lücken werden in
[`../deploy/single-host/VALIDATION.md`](../deploy/single-host/VALIDATION.md)
geführt.
