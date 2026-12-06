# Validierung

**[English](VALIDATION.md) · [Deutsch](VALIDATION.de.md) · [简体中文](VALIDATION.zh-CN.md) · [繁體中文](VALIDATION.zh-TW.md)**

## Automatisierte Prüfungen

- vollständige Go-Suite mit `-tags goolm`
- Regressionstests für Agent-Protokoll, Identität, Medien und QR-Anmeldung
- Single-Host-Konfigurations-, unbeaufsichtigte Installations- und WCF-Patch-Tests
- erfolgreiche Prüfung beider Compose-Bereitstellungen
- Syntaxprüfung der Bereitstellungsskripte

## Abgeschlossene Live-Prüfungen

- WeChat 3.9.12.51 und WeChatFerry 39.5.2 unter Wine
- Matrix → WeChat: Text und PNG
- WeChat → Matrix: Text, JPEG, PDF und Sprachnachrichten
- erwartete MIME-Typen und Dateisignaturen heruntergeladener Matrix-Medien
- unbeaufsichtigte Erstinstallation bis zum Matrix-QR-Anmeldeablauf
- erfolgreiche QR-Anmeldung und Smartphone-Bestätigung gemerkter Konten
- Verschlüsselung bis zur Bridge für neue und bestehende Räume
- Synchronisierung von Kontakt- und Gruppennamen sowie Avataren in bestehende Portale
- automatische Wiederverbindung nach reinem Bridge-Neustart mit neuem Rundlauf
- Online-Sicherung der Bridge-Datenbank und isolierte SQLite-Wiederherstellung

## Prüfung des nativen Linux-Agenten (2026-12-05)

- 71 Agent- und 14 Deployment-Tests bestanden; unter Linux sind beide
  Wine-/Linux-Pfadzuordnungen enthalten
- das schlanke native Image hatte 2.638.076.552 Byte, etwa 65 MB mehr als das
  frühere reine Wine-Image, wobei der Windows-Python-Rückfall erhalten bleibt
- auf der isolierten Test-VM mit 8 GiB nutzte der abgemeldete Agent in einer
  Momentaufnahme 1,439 GiB statt zuvor 1,918 GiB; das ist keine Kapazitätszusage
- natives WCF-RPC, Bot-Ping, QR-Bildupload, Windows-Python-Rückfall und
  Wiederverbindung nach reinem Bridge-Neustart bestanden
- ein angemeldeter Test der nativen Laufzeit am 06.12.2026 bestätigte den
  WeChat-Fotoempfang nach Matrix, zeigte aber Regressionen beim Matrix-Fotoversand
  nach WeChat, beim WeChat-Videoempfang nach Matrix und bei nativen Zitaten
- Korrekturen für absolute ausgehende Medienpfade, native Video-Downloads und
  Typ-57-Zitate bestehen die automatisierten Linux-Tests; alle drei benötigen
  noch einen neuen angemeldeten Live-Test, bevor sie als wiederhergestellt gelten
- die vorhandenen Produktionsnachweise oben bleiben davon unberührt; für die
  native Laufzeit ist noch keine Funktionsgleichheit nachgewiesen

## Verbleibende operative Prüfungen

- vollständiges Wine-Volume stoppen, kopieren und auf isoliertem Host wiederherstellen
- Anmeldung und Nachrichten nach einem kalten Host-Neustart erneut testen
- Spitzenwerte von Arbeitsspeicher und Datenträgerwachstum langfristig beobachten
- Gruppen-, Erwähnungs-, Widerrufs- und Double-Puppeting-Abdeckung erweitern
- vollständiges Sticker-Medium und Vorschaubild-Fallback live testen

Die Bereitstellung ist für kontrollierten Betrieb mit einem Matrix-Besitzer und
einem eigenen WeChat-Konto gedacht. Einen Rückfallweg beibehalten und
automatisierte Prüfungen nicht als Nachweis für oben ausdrücklich offene Punkte
behandeln.
