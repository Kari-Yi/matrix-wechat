# Ein Linux-Gerät für die Matrix–WeChat-Bridge

**Kein zusätzlicher Synapse und keine Windows-VM.** Dein vorhandener Matrix-Server
bleibt bestehen. Auf einem x86_64-Linux-Gerät laufen zwei Container: die Go-Bridge
und WeChat mit dem Python-Agent unter Wine.

**Experimentell:** Die Wine-Kombination ist noch nicht live getestet. Der Umbau
beseitigt das Windows-Gastbetriebssystem, nicht den Ressourcenbedarf des
WeChat-Clients. Eine konkrete RAM-Ersparnis ist noch nicht gemessen.

Voraussetzungen: Docker Engine + Compose, python3-yaml, curl, sudo und SSH.
Im Ordner deploy/single-host ausführen:

~~~sh
bash setup.sh hatsune.at https://matrix.hatsune.at \
  http://BRIDGE-LAN-IP:17778 @DEIN_BENUTZER:hatsune.at
~~~

IP und Benutzer ersetzen. Die IP muss vom bestehenden Matrix-Server erreichbar
sein. Anschließend data/bridge/registration.yaml auf den bestehenden Server
kopieren, dort unter app_service_config_files eintragen und Synapse neu starten.
Keine zweite Registrierung mit denselben Bot-/Ghost-Namen parallel aktivieren.

~~~sh
docker compose up -d
ssh -L 5900:127.0.0.1:5900 BENUTZER@BRIDGE-LAN-IP
~~~

Mit einem VNC-Viewer localhost:5900 öffnen, WeChat installieren und am Handy den
Login bestätigen. Danach in Matrix dem Bot schreiben: !wechat login und !wechat ping.
Port 5900 bleibt lokal; 20002 und die Hook-Ports werden nicht veröffentlicht.
Port 17778 nur für den Homeserver freigeben. Außerhalb des vertrauenswürdigen LANs
HTTPS über einen Reverse Proxy verwenden.

Agent immer mit docker compose restart agent komplett neu starten, damit kein
zweiter Hook in dieselbe Sitzung injiziert wird. Bestehende Matrix-Portale und
Schlüssel werden nicht automatisch migriert. Vor einer Ablösung Text, Medien,
Neustart und Datenerhalt live prüfen.

[Vollständige Einrichtung, Datensicherung und Grenzen](README.md)

Browser-Login / browser login: forward port 6080 with SSH
(`ssh -L 6080:127.0.0.1:6080 USER@LINUX-HOST`) and open
http://localhost:6080/vnc.html in your browser. This port is also loopback-only.

[Live validation status / aktueller Teststand](VALIDATION.md)
