# Versionshinweise

**[English](RELEASE-NOTES-EN.md) · [Deutsch](RELEASE-NOTES-DE.md) · [简体中文](RELEASE-NOTES-ZH-CN.md) · [繁體中文](RELEASE-NOTES-ZH-TW.md)**

## Aktueller Entwicklungsstand

- Go-Bridge für aktuelles Synapse- und mautrix-go-Verhalten modernisiert
- veralteten Agenten durch WeChatFerry 39.5.2 und WeChat 3.9.12.51 ersetzt
- Linux-Integration und Single-Host-Wine-Deployment ergänzt
- QR-Anmeldung über Matrix, Fortsetzung gespeicherter Konten und
  unbeaufsichtigte Erstinstallation ergänzt
- Agent-Identität, serialisierten WCF-RPC-Zugriff und Empfangsstart abgesichert
- Medienparser und Bestätigungen ohne erneut übertragenen Payload ergänzt
- persistente Logs, begrenzte Docker-Logs und Deploymenttests ergänzt

## Verifiziertes Verhalten

- Text in beide Richtungen
- Matrix → WeChat Bilder
- WeChat → Matrix Bilder, PDF-Dateien und Sprachnachrichten
- Portal-Routing und Wiederanlauf nach reinem Bridge-Neustart
- vollständige Go-Suite, Agent- und Single-Host-Deploymenttests

[`deploy/single-host/VALIDATION.md`](../deploy/single-host/VALIDATION.md) trennt
automatische, live bestandene und noch offene Prüfungen.
