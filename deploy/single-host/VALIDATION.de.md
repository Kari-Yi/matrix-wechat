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
