# Roadmap

**[English](ROADMAP.md) · [Deutsch](ROADMAP.de.md) · [简体中文](ROADMAP.zh-CN.md) · [繁體中文](ROADMAP.zh-TW.md)**

## Härtung für den Produktivbetrieb

- QR-Anmeldung nach einem kalten Agent- und Host-Neustart verifizieren
- vollständige Sicherung eines gestoppten Wine-Volumes und isolierte
  Wiederherstellung testen
- Zustandsprüfungen für Matrix, WebSocket, WCF-Empfang und WeChat-Anmeldung ergänzen
- Rückfall für Bridge- und Agent-Updates dokumentieren und praktisch testen
- Spitzenwerte von Arbeitsspeicher und Datenträgerwachstum im Langzeitbetrieb messen

## Kompatibilität und Funktionen

- Gruppenchat-, Erwähnungs-, Antwort- und Widerrufstests erweitern
- Double Puppeting mit aktuellem Synapse verifizieren
- zusätzliche Medienformate unterstützen, wenn WeChatFerry stabile Daten liefert
- neuere WeChat-/WeChatFerry-Paare nur in einer isolierten Umgebung bewerten

Änderungen werden erst nach automatisierter Regressionstest-Abdeckung und einem
wiederholbaren Ende-zu-Ende-Test in den unterstützten Pfad aufgenommen.
