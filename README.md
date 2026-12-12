# Brigarde AI Studio v5.1 – PebbleHost

Diese Edition führt die Chat-Oberfläche mit animiertem Verarbeitungsstatus auf einem PebbleHost-Python-Hosting aus. Ein Telefon muss dafür nicht eingeschaltet bleiben. **Eine externe KI-API wird weiterhin benötigt**, solange kein eigener kompatibler Modellserver verfügbar ist. Wissensspeicherung ist **kein Modelltraining**.

## Inhalt

- `bot.py`: Komplette Python-App mit responsiver Web-Chatoberfläche und Live-Statusanzeige. Nur Python-Standardbibliothek (Python 3.9+).
- `server_config.json`: Host und Netzwerkport.
- `requirements.txt`: Keine zusätzlichen Pakete erforderlich.
- `test_pebble.py`: Offline-Tests, nicht als Startdatei verwenden.

## Installation: PebbleHost Python Bot Hosting

1. Öffne https://panel.pebblehost.com/ und wähle deinen **Python Bot Hosting**-Dienst. Der gewöhnliche Minecraft-Server oder cPanel-Webhosting ist für dieses Programm kein Ersatz.
2. Lade `bot.py`, `requirements.txt` und `server_config.json` mit dem **File Manager** hoch. Falls im Panel bereits ein anderes `bot.py` läuft, sichere dieses vorher und überschreibe es nicht unbedacht.
3. Gehe zu **Additional Ports → Add Port**. Kopiere den tatsächlich zugewiesenen **TCP-Port** sowie die öffentliche IP-Adresse. Falls das Panel keine zusätzlichen Ports anbietet, frage PebbleHost nach der Web-Port-Freigabe deines konkreten Tarifs.
4. Bearbeite `server_config.json`: Ändere nur die Zahl bei `port` auf den zugewiesenen Port. `host` muss `0.0.0.0` bleiben. Falls die Plattform `BRIGARDE_PORT`, `SERVER_PORT` oder `PORT` als Umgebungsvariable setzt, hat diese Vorrang.
5. Unter **Pebblehost Loader → Bot Start File** trage `bot.py` ein. Die offizielle PebbleHost-Anleitung bestätigt, dass dieser Dateiname frei wählbar ist und die Python-Version im Panel konfiguriert werden kann. Wähle Python **3.9 oder neuer**.
6. Starte den Dienst unter **Console**. Dort erscheint `Port: ...` und ein langer **Studio-Zugangsschlüssel**. Dieser Schlüssel wird automatisch erzeugt und im privaten Ordner `Brigarde_AI_Data/access_key.txt` gespeichert. **Nicht veröffentlichen!** Er ist nicht identisch mit deinem KI-API-Key.
7. Richte eine **HTTPS-Domain / Reverse-Proxy** ein. Erst danach solltest du den Studio-Zugangsschlüssel und deinen KI-API-Key im Browser eingeben. Ein direkter HTTP-Link `http://SERVER-IP:PORT/` eignet sich höchstens für einen kurzen Funktionstest ohne reale Passwörter; die Übertragung ist nicht verschlüsselt.
8. Besuche die HTTPS-Adresse, logge dich mit dem Studio-Zugangsschlüssel ein, öffne **Einstellungen** und füge deinen OpenRouter- oder OpenAI-Key ein. Der KI-API-Key wird **nur im Arbeitsspeicher** vorgehalten und muss nach einem Neustart neu eingegeben werden.

### Wenn die Oberfläche nicht erreichbar ist

- Der **PebbleHost-Port** muss dem Eintrag `port` entsprechen (z. B. `port: 21345`, nicht der voreingestellte Port 8765).
- `host` muss `0.0.0.0` lauten; `127.0.0.1` ist von außerhalb des Servers nicht erreichbar.
- Prüfe, dass `bot.py` als **Startdatei** ausgewählt wurde und die PebbleHost-Konsole `Port: ...` ausgibt.
- Vergewissere dich, dass die zugewiesene IP/Port-Kombination über deinen Hosting-Tarif öffentlich erreichbar ist.
- Falls die Anmeldung über den Reverse-Proxy nicht funktioniert, muss dieser `Host` und `X-Forwarded-Proto: https` korrekt weitergeben.
- **Nicht** `127.0.0.1:8765` im Browser des Telefons öffnen: Das würde auf das Telefon zeigen, nicht auf den PebbleHost-Server.

## Funktionen

- Deutlich sichtbare, pulsierende **KI-arbeitet-Karte** + Sekundenanzeige + echte, vom Server gemeldete Verarbeitungszustände (keine erfundenen Denkprozesse).
- Chatverläufe und Wissensdatenbank in SQLite unter `Brigarde_AI_Data/`.
- Download offizieller Programmdokumentationen in kleinen Mengen, optional regelmäßig während das Programm läuft.
- Projektordner `Brigarde_AI_Data/workspace` mit Dateieditor, Lese- und KI-Schreibvorschlägen nach Freigabe.
- **Python-Syntax prüfen**, jedoch auf dem Shared-Host **keinen beliebigen Python-Code ausführen**.
- Zugangsschutz mit zufälligem Studio-Passwort, HTTP-only-Sitzungscookie, Herkunftskontrolle und Begrenzung falscher Logins.
- Export der eigenen Texte als JSONL und vollständiges ZIP-Backup ohne Studio-Zugangsschlüssel und ohne KI-API-Key.

## Bestehende Daten und Updates

Die bisherige Android-Version speichert ihre Daten auf deinem Telefon; sie werden durch den Upload der Hosting-App **nicht automatisch übernommen**. Der PebbleHost-Ordner `Brigarde_AI_Data` bleibt zwischen normalen Programm-Neustarts bestehen, kann bei Neuinstallationen oder Serverlöschungen jedoch verloren gehen. Verwende regelmäßig die eingebaute Backup-Funktion.

## Sicherheit

- **HTTPS zwingend für echte Zugangsdaten.** Der Python-Server selbst bietet kein HTTPS. Verwende einen TLS-terminierenden Reverse-Proxy oder einen anderen sicheren Zugriff.
- Das Studio-Zugangspasswort liegt in `Brigarde_AI_Data/access_key.txt`. Kein API-Key ist im Code hinterlegt.
- Der Modell-API-Key bleibt nur im RAM und wird nicht in `settings.json` geschrieben. Nach Restart neu eintragen.
- Web-Oberfläche niemals ohne Login veröffentlichen.
- Als Einzelbenutzer-Dashboard vorgesehen; kein Mehrbenutzer- und Rollen-System.
- Ein KI-Modell wird hier **nicht** trainiert. Laut PebbleHosts AUP sind AI/ML-Trainingsworkloads auf Shared-Hosting untersagt, für Dedicated Server nur mit vorheriger schriftlicher Genehmigung. **Nicht versuchen, die Nutzungsbedingungen durch Hintergrundtraining zu umgehen.**

## Quellen

- [PebbleHost: Python Bot Hosting Einrichtung](https://help.pebblehost.com/en/discord-bot-hosting/how-to-setup-your-python-based-discord-bot)
- [PebbleHost: Python Bot Hosting / zusätzliche Ports](https://pebblehost.com/python-discord-bot-hosting)
- [PebbleHost: Reverse Proxy](https://help.pebblehost.com/en/minecraft/how-to-setup-a-reverse-proxy)
- [PebbleHost Nutzungsbedingungen / AUP](https://pebblehost.com/src/PebbleHost_TOS.pdf)

## Lokale Tests

```bash
python -m unittest -v test_pebble.py
```

**Achtung:** PebbleHosts Pterodactyl-Python-Bot-Dienst wurde in dieser Umgebung nicht live verwendet; das Programm und seine HTTP-API wurden nur lokal getestet. Dein genauer Port, HTTPS-Reverse-Proxy und die API-Verbindung müssen beim Einsatz auf deinem PebbleHost-Tarif geprüft werden.


## Website direkt in der PebbleHost-Konsole anzeigen (v5.2)

Beim Start erscheint eine zusätzliche Zeile **WEBSITE / CHAT-OBERFLAECHE**.
Ist auf PebbleHost eine öffentlich erreichbare `SERVER_IP` als Umgebungsvariable vorhanden, wird eine URL der Form `http://SERVER-IP:PORT/` angezeigt. Der Port kommt weiterhin aus der PebbleHost-Umgebung (beispielsweise `SERVER_PORT`).

Falls der Hoster keine öffentliche Adresse übermittelt, wird bewusst **kein erfundener Link** angezeigt. Öffne in diesem Fall im PebbleHost-Panel `Additional Ports` bzw. `Network` und kopiere den öffentlichen Host. Du kannst die Adresse in `server_config.json` unter `public_url` eintragen, beispielsweise eine eigene HTTPS-Domain. Alternativ wird die Umgebungsvariable `BRIGARDE_PUBLIC_URL` unterstützt.

**Sicherheit:** Eine `http://`-Adresse ist unverschlüsselt; melde dich mit dem Studio-Zugangsschlüssel nur über eine korrekt eingerichtete HTTPS-Domain/Reverse-Proxy an. Der Link enthält absichtlich keine API-Keys oder Login-Schlüssel. Wenn ein Schlüssel in einem Screenshot sichtbar wurde, ersetze ihn in der lokalen Datei `Brigarde_AI_Data/access_key.txt` (bei gestopptem Server) oder setze einen neuen Wert für `BRIGARDE_ADMIN_PASSWORD`.

Nach einem GitHub-Update müssen die Dateien bei PebbleHost synchronisiert und der Prozess neu gestartet werden. Ein GitHub-Commit aktualisiert den laufenden Server nicht automatisch.

## Zugangsschluessel direkt aus PebbleHost kopieren (v5.3)

Nach **Git Pull** und einem Neustart steht in der Konsole eine eigene Zeile:

```text
KEY=DEIN_PERSOENLICHER_ZUGANGSSCHLUESSEL
```

Nur den Teil **nach** `KEY=` kopieren und in der Login-Oberflaeche einsetzen.
Neue Schluessel sind mit 24 Zeichen kurz genug fuer viele mobile Konsolenfenster und trotzdem zufaellig (144 Bit). Bestehende Schluessel bleiben bis zur aktiven Rotation unveraendert.

Wenn das PebbleHost-Panel die Textauswahl auf deinem Handy nicht erlaubt:
**File Manager -> Brigarde_AI_Data -> access_key.txt** oeffnen und dort
**Alles markieren -> Kopieren**. Die Datei enthaelt nur deinen Zugangsschluessel.

**Achtung:** Der bisherige Schluessel war auf einem Screenshot lesbar.
Bitte den Server stoppen, `Brigarde_AI_Data/access_key.txt` loeschen
und dann den Server neu starten, damit ein neuer, kuerzerer Schluessel entsteht.
Damit werden weder Chats noch die KI-Einstellungen geloescht. Der
Schluessel gehoert nicht in GitHub, Discord oder Screenshots.

Die Konsolenoberflaeche selbst kontrolliert PebbleHost; eine echte
Ein-Klick-Clipboard-Schaltflaeche laesst sich nicht mit Python erzwingen.


## Browser-Seite zum Kopieren des Zugangsschluessels (v5.4)

Du musst den langen Schluessel nicht mehr im PebbleHost-Terminal markieren.

1. In PebbleHost **Git Pull** ausfuehren und Server **neu starten**.
2. In der Konsole steht **EINMAL-CODE: 12345678** (Beispiel, deine acht Ziffern sind anders).
3. Die Seite **/copy-key** deiner KI im Browser oeffnen, z. B. ueber den Link auf der Loginseite.
4. Zahlencode eintippen, **Schluessel anzeigen** und **Schluessel kopieren** tippen.

Der PIN gilt 15 Minuten, kann nur ein einziges Mal verwendet werden und ist auf
fuenf falsche Versuche pro IP sowie 20 falsche Versuche global begrenzt.
Ist er abgelaufen, starte den Server neu. Bestehende Schluessel werden bei einem
Neustart **nicht** automatisch ausgetauscht.

**Sicherheit:** Die /copy-key-Webseite ist oeffentlich erreichbar, gibt aber
ohne korrekten zeitlich begrenzten PIN keinen Zugangsschluessel aus. Verwende
unbedingt eine **HTTPS-Domain** bevor du vertrauliche Daten eingibst.
Auf deinem bisherigen HTTP-Link koennten PIN und Schluessel abgefangen werden.
Der bereits auf einem Screenshot sichtbare Studio-Schluessel sollte
erneuert werden: Stop -> Brigarde_AI_Data/access_key.txt loeschen -> Start.
KI-Schluessel und Chatdaten nicht auf GitHub hochladen.

Falls die Clipboard-Funktion auf einer HTTP-Seite vom Browser blockiert
wird, kann das Schluesselfeld per langem Tippen markiert werden.
