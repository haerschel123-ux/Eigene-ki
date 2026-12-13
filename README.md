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


## Browser-Seite zum Kopieren des Zugangsschluessels (v5.5)

Du musst den langen Schluessel nicht mehr im PebbleHost-Terminal markieren.

1. In PebbleHost **Git Pull** ausfuehren und Server **neu starten**.
2. In der Konsole steht **EINMAL-CODE: 1234** (Beispiel, deine vier Ziffern sind anders).
3. Die Seite **/copy-key** deiner KI im Browser oeffnen, z. B. ueber den Link auf der Loginseite.
4. Zahlencode eintippen, **Schluessel anzeigen** und **Schluessel kopieren** tippen.

Der PIN gilt 5 Minuten, kann nur ein einziges Mal verwendet werden und ist auf
zwei falsche Versuche pro IP sowie drei falsche Versuche global begrenzt.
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


## "Lerne alles" und echtes Modelltraining (v5.6)

Die Brigarde-AI-Weboberflaeche bietet jetzt den Befehl **Lerne alles**.
Dieser Befehl ist fuer _Trainingsdaten-Sammlung_ gedacht, nicht fuer GPU-Training
auf PebbleHost. So funktioniert er:

1. Melde dich auf der HTTPS-gesicherten Brigarde-AI-Webseite an.
2. Waehle **OpenRouter**, gib deinen API-Key ein und verwende vorzugsweise
   ein fuer Text-Destillation freigegebenes Modell.
3. Schreibe im Chat exakt **Lerne alles** oder **Brigarde, lerne alles was du zu lernen hast**.
4. Deine KI sucht bis zu 8 neue, geeignete Aufgaben aus **deinen eigenen**
   bisherigen Fragen. Offensichtliche Geheimnisse werden gefiltert.
5. Die Fragen gehen an OpenRouter. Die API fordert mit
   `provider: {"enforce_distillable_text": true}` explizit nur Provider
   an, deren Modellantworten zum Trainieren anderer Modelle genutzt werden
   duerfen. Pruefe trotzdem die spezifische Modelllizenz.
6. Das System speichert bis zu 8 neue Antworten mitsamt Herkunft und
   Erstellungsdatum in
   `Brigarde_AI_Data/training/examples.jsonl`. Frueher verwendete Fragen
   werden per SHA-256 erkannt und nicht doppelt eingespeichert.
7. Unter **Wissen & Lernen** erscheinen die Anzahl gespeicherter
   Trainingsbeispiele und der Status. Du kannst die private JSONL
   herunterladen. **Die trainierten Gewichte stehen weiterhin auf Nein**,
   solange kein separates Modelltraining ausgefuehrt wurde.

Die Sammlung kann OpenRouter-API-Kosten verursachen. Sie wird nur durch
deinen Befehl gestartet; pro Aufruf maximal acht Fragen. Wenn du im Chat
`openrouter/free` benutzt, sucht die Pipeline im Modellkatalog nur nach
**kostenlosen, fuer Destillation freigegebenen** Lehrermodellen.
Wenn kein kompatibles Modell zur Verfuegung steht, wird der Lauf mit
einer Fehlermeldung beendet, ohne auf ein kostenpflichtiges Modell
umzuschalten. Aktuelle Quellen:
https://openrouter.ai/collections/distillable-models/
https://openrouter.ai/docs/api/api-reference/models/list-all-models-and-their-properties

**Die originalen Trainingsdaten fremder KI-Modelle lassen sich NICHT ueber
einen OpenRouter-Token auslesen.** Auch die Gewichte von OpenRouter-Modellen
werden durch diese Funktion nicht heruntergeladen.

### Ein eigenes neuronales Modell wirklich trainieren (separate GPU)

**Nicht** auf PebbleHost ausfuehren. Auf dem eigenen oder gemieteten
NVIDIA-GPU-Rechner die Datei
`brigarde_training_examples.jsonl` aus dem Lernbereich
herunterladen und dort privat ablegen:

```bash
python -m pip install -r requirements-gpu.txt
python train_gpu.py --dataset brigarde_training_examples.jsonl --output brigarde-lora
```

Der Trainer fine-tuned das offene Modell
`Qwen/Qwen2.5-0.5B-Instruct` mit einem LoRA-Adapter. Das ist ein
kleines **Experimentiermodell**, kein GPT-6-Ersatz. Das Modell hat eine
Apache-2.0-Lizenz, aber vor jedem echten Training muessen Herkunft,
Rechte und Qualitaet der generierten Beispiele geprueft werden.
Die Datensaetze sind als `reviewed: false` markiert und sollten
vor ernsthaftem Training manuell oder durch unabhaengige Tests
bewertet werden.

Der Trainer erzeugt nach Abschluss neue **Adaptergewichte** im
Verzeichnis `brigarde-lora`. Diese Dateien allein ersetzen noch
nicht die API: Fuer Schluessel-unabhaengige Chats wird ein separater
Inferenzserver mit Basismodell + trainiertem Adapter benoetigt.
Ein Trainingsrechner und die Integration eines GPU-Workers sind
noch nicht konfiguriert; der Chatbefehl startet deshalb noch
**keinen autonomen GPU-Trainingsjob**.

### Wichtig: PebbleHost und Datenschutz

Laut den PebbleHost-Nutzungsbedingungen sind Machine-Learning-Training
und vergleichbare hohe Rechenlasten auf Shared-Hosting-Diensten untersagt:
https://pebblehost.com/src/PebbleHost_TOS.pdf

Deshalb trennt das Projekt Chat/Webserver und eigentlichen GPU-Trainer.
Alle Trainingsdaten bleiben privat auf deinem Server; sie werden
nicht zu GitHub hochgeladen. Die Beispiele enthalten deine eigenen
Fragen, daher koennen darin dennoch vertrauliche Informationen
stecken: vor Weitergabe pruefen, HTTPS verwenden, keine API-Keys
in Prompts schreiben und den GPU-Rechner absichern.

Tests (ohne GPU und ohne echte API-Anfragen):
```bash
python -m unittest -v test_pebble test_learning_pipeline
```


## v5.7 – Öffentliche Daten und KI-Bilder

### Öffentliches ZIP importieren

Das separat bereitgestellte **Brigarde_AI_Public_Training_Data.zip** enthält:
- 367 Wissensabschnitte aus der Python-3.13-Sprachreferenz (Python Software Foundation, PSF-2.0).
- 141 maschinell abgeleitete Frage-Antwort-Beispiele (noch nicht manuell geprüft).
- manifest.json, knowledge.jsonl, sft_examples.jsonl, LICENSE_PYTHON_SOURCE.txt, Quellen und Anleitung.

Dies ist ein **kleines Starterpaket**, nicht die Gesamtheit öffentlicher Trainingsdaten. Öffentlich verfügbare Daten unterliegen unterschiedlichen Lizenzen.

Nach Git Pull und Neustart von PebbleHost: **Wissen & Lernen → Datensatz-ZIP importieren**. Wähle die ZIP-Datei und tippe auf **Datensatz-ZIP importieren**. Sofort abrufbares Wissensmaterial wird in der SQLite-Datenbank gespeichert. Die Trainingsbeispiele werden getrennt unter Brigarde_AI_Data/training/imported_examples.jsonl gespeichert; ein zweiter Import legt keine Duplikate an. Du kannst diese Datei in der Oberfläche herunterladen.

Der Import akzeptiert nur klar deklarierte JSONL-Felder und führt keinerlei ZIP-Skripte aus. Max. 4 MB ZIP, 2000 Wissensabschnitte, 1000 Trainingsbeispiele.

**Wichtig:** Das Importieren trainiert **nicht** das neuronale Modell. Die optionalen Trainingsbeispiele sind noch nicht bewertet. Für tatsächliches Fine-Tuning nutze train_gpu.py auf einem separaten GPU-Rechner. Für das Python-Dokumentationsformat sind source=python_docs_psf, license=PSF-2.0 und public_documentation=true erforderlich.

### Bilder erkennen

Unter **Bilder & KI-Vision** kannst du ein PNG/JPG/WebP (max. 3 MB) auswählen. Wähle ein geeignetes OpenRouter-Vision-Modell (Vorschlag: google/gemini-3-flash-preview), schreibe die Frage und tippe auf **Bild analysieren**. Das Bild geht über die OpenRouter-API an dieses Modell. Modell- und Anbieterunterstützung erforderlich.

### Bilder generieren

Im selben Menü Modell (Vorschlag: bytedance-seed/seedream-4.5), Bildbeschreibung und Format eingeben. **Bild generieren** und die mögliche Abrechnung bestätigen. **Bild speichern** lädt das fertige Bild herunter. Die Implementierung nutzt die offizielle OpenRouter Images API POST /api/v1/images mit response_format=b64_json.

Die API kann Geld kosten. Das sind externe Bildmodelle, kein eigenes Bildmodell von Brigarde AI.

### PebbleHost-Installation

1. **Git Pull** ausführen, anschließend Server neu starten.
2. In der Konsole muss **v5.7-pebble** stehen.
3. Wichtig: bot.py und studio_addons.py müssen beide vorhanden sein.
4. Im Browser die Brigarde-AI-Seite neu laden und in den Einstellungen OpenRouter mit API-Key auswählen.
5. Die beiden neuen Bereiche nutzen.

Bei ModuleNotFoundError: studio_addons: Prüfe, ob studio_addons.py im gleichen Ordner wie bot.py liegt. Für Bilderkennung brauchst du ein Vision-Modell; für Bilderstellung ein Image-API-Modell. Die Live-API-Aufrufe konnten ohne deinen privaten Key noch nicht geprüft werden.

**Sicherheit:** Deine aktuelle direkte Serveradresse ist HTTP. Vor der Übertragung von Bildern oder API-Keys einen HTTPS-Reverse-Proxy / eine HTTPS-Domain einrichten, sonst können Daten abgefangen werden. Bilder werden nicht automatisch als Trainingsdaten gespeichert.

**Tests:** python -m unittest -v test_pebble test_learning_pipeline test_studio_addons

Offizielle API-Dokumentation:
https://openrouter.ai/docs/guides/overview/multimodal/image-generation
https://openrouter.ai/docs/guides/overview/multimodal/image-understanding

## v5.8 – Große, legal lizenzierte Trainingsdaten-Sammlung

Für Brigarde AI steht in der ChatGPT-Unterhaltung eine Download-Sammlung mit **32 einzelnen Import-ZIPs** bereit:
- 14 Python-ZIPs (Python-Standardbibliothek und Python-Sprachreferenz, PSF-2.0)
- 4 TypeScript/JavaScript-API-ZIPs (Apache-2.0)
- 14 Go-Standardbibliothek-ZIPs (BSD-3-Clause)

**18.251 Wissenseinträge und 12.051 automatisch abgeleitete Frage-Antwort-Beispiele**. Die Beispiele sind nicht unabhängig qualitätsgeprüft, und die Anzahl allein garantiert keine guten Modellantworten.

**Import ab v5.9.2:** Das vollständige **Brigarde_AI_Alle_Trainings_ZIPs.zip** (ca. 4,5 MB) direkt auswählen und importieren, **ohne es vorher zu entpacken**. Die KI verarbeitet die 32 enthaltenen Datensatz-ZIPs automatisch. Alternativ ist weiterhin der Einzelimport möglich. Maximale Uploadgröße pro ZIP: **25 MB**. Die Importfunktion prüft jetzt die Quellen-Lizenzen PSF-2.0, Apache-2.0, BSD-3-Clause, CC0 und MIT. Lizenz und Herkunft sind in jedem Datensatz enthalten. Der ZIP-Importer führt keine Programme aus.

Die Datei **Brigarde_AI_12051_SFT_Trainingsbeispiele.zip** enthält zusätzlich alle SFT-Beispiele als eine gemeinsame JSONL-Datei (nach Entpacken). Sie ist **für einen separaten GPU-Trainingsrechner**, nicht für den ZIP-Importer der Weboberfläche.

Vollständige Trainingsdaten anderer kommerzieller Modelle kann ein OpenRouter-Token nicht auslesen. Große öffentliche Datensätze wie The Stack umfassen mehrere TB und wurden hier nicht vollständig gespiegelt.

Ein Import erweitert die Wissensdatenbank, **nicht** das trainierte neuronale Modell. Die zusätzliche LoRA-Trainingsdatei train_gpu.py läuft ausschließlich auf geeigneter GPU-Hardware und nicht auf PebbleHost Shared Hosting. Bei diesem experimentellen Datenmaterial sollten die automatisch konstruierten Beispiele vor echtem Training geprüft und ggf. bereinigt werden.


## v5.9.1 – Größere Datei- und Bildanhänge direkt im Chat

Über den **＋-Button** links neben dem Chat-Eingabefeld können ab Version 5.9.1
**bis zu 10 Dateien und maximal 25 MB insgesamt** pro Nachricht angehängt werden.

Dateigrößen je Datei:
- Bilder (JPG, PNG, WebP): **8 MB**
- PDF: **10 MB**
- ZIP, DOCX: **10 MB**
- Programmier-/Log-/Textdateien einschließlich DayZ **.ADM und .RPT: 1 MB**

Die Browseroberfläche und der Python-Server überprüfen dieselben Grenzen.
Der Datei-Zähler zeigt die Anzahl sowie die gesamte Größe bereits ausgewählter
Anhänge an. Im Backend ist das maximale JSON-Anfragevolumen für /api/chat
auf 35 MB erhöht, da Base64 beim Hochladen zusätzlichen Platz braucht.

**Modellkontext:** Bei großen Code-/Log-/Textdateien wird nur ein klar
gekennzeichneter Auszug aus Anfang und Ende an das KI-Modell gesendet
(insgesamt maximal ca. 55.000 Zeichen Textkontext), nicht der vollständige
1-MB-Dateiinhalt. Bei .RPT/.ADM/.log wird der Dateiabschluss bevorzugt,
um Fehlermeldungen besser zu finden. Bilder und PDFs werden als Anhänge
an das gewählte multimodale Modell weitergegeben; weitere Limits und
Kosten können vom KI-Anbieter abhängen.

Im Chat hochgeladene Anhänge werden nicht als Binärdateien auf dem
PebbleHost-Server gespeichert; im Chatverlauf bleiben nur die Dateinamen.
ZIP-Inhalte werden niemals ausgeführt. Vor dem Hochladen sensibler Dateien
unbedingt HTTPS einrichten: die bisherige HTTP-Adresse ist unverschlüsselt.

## v5.9.2 – Trainingsdaten-Import auf 25 MB korrigiert

Das frühere 4-MB-Limit betraf **den Trainingsdaten-Importer** und war vom 25-MB-Chat-Anhangslimit getrennt. Es wurde jetzt in **allen drei Ebenen** auf 25 MB angehoben: JavaScript-Dateiauswahl, Python-HTTP-Anfrage (35 MB JSON inkl. Base64) und Datensatz-Parser. Eine ZIP kann ein direktes Datensatzpaket oder ein Sammelarchiv mit bis zu 64 untergeordneten Datensatz-ZIPs enthalten. Bei der 32er-Sammlung können alle Pakete mit **einem Upload** importiert werden. Unkomprimierte Daten werden zur Sicherheit separat begrenzt; ZIP-Inhalte werden nicht als ausführbare Dateien extrahiert.

Der Import verarbeitet Wissen und Trainingsbeispiele, trainiert aber weiterhin **keine Modellgewichte**. Größere ZIPs können auf schwächeren Hosting-Plänen länger benötigen; bei vorgeschalteten Webservern können zusätzliche Uploadlimits gelten.


## Version 6.0 – Trainings-Uploads mit echtem Fortschritt, Mehrfach-ZIPs und automatische Bilder

### Der Upload-Fehler "Failed to fetch" wird umgangen

Bis v5.9.2 wurde die komplette ZIP-Datei als eine riesige Base64-JSON-Anfrage
an den Python-Webserver geschickt. Auf langsamen Handy- und Hosting-Verbindungen
konnte diese Anfrage abbrechen. Version 6.0 nutzt stattdessen:

- **Binäre 512-KB-Blöcke**, die der Server einzeln bestätigt.
- **Bis zu 100 MB pro ZIP-Datei**, max. 30 ZIP-Dateien pro Auswahl.
  Die ZIPs werden nacheinander importiert; der Speicherbedarf auf dem Server
  wächst dadurch nicht proportional zur Zahl der ausgewählten Dateien.
- **Sammel-ZIPs**: Die bestehende Brigarde_AI_Alle_Trainings_ZIPs.zip mit
  32 innenliegenden ZIP-Dateien kann direkt hochgeladen werden.
- **Echte Server-Rückmeldung**: Übertragene Bytes, erkannte Unterpakete,
  neue Wissenseinträge und neue Trainingsbeispiele. Der Import wird in einem
  Server-Thread erledigt, nicht innerhalb eines HTTP-Requests.
- **Importverlauf**: Die letzten 20 erfolgreichen/fehlgeschlagenen Ergebnisse
  liegen unter Brigarde_AI_Data/training/import_history.json und werden im
  Bereich "Wissen & Lernen" angezeigt – auch nach dem Browser-Neuladen.
- **Duplikatsicherheit**: Ein erneut importiertes Paket erzeugt nach dem
  ersten erfolgreichen Import keine doppelten Wissenseinträge.

Es gelten Sicherheitslimits bei der Entpackung (u. a. 110 MB für den äußeren
Inhalt, insgesamt 150 MB dokumentierten Daten, max. 128 Unterpakete und
100.000 Wissenseinträge bzw. Beispiele pro Sammel-Import). Das Programm
führt keine Skripte aus hochgeladenen ZIPs aus. Der Speicherplatz deines
PebbleHost-Tarifs bleibt eine zusätzliche Begrenzung.

Upload-Anleitung: PebbleHost **Git Pull**, Server-Neustart, Browserseite
vollständig neu laden, "Wissen & Lernen" öffnen, mehrere ZIPs auswählen
und "ZIPs importieren" drücken. Auf **Erkannt/Import bestätigt** achten.
Nur "übertragen" bedeutet noch nicht, dass die Daten eingelesen wurden.
Bei "Import fehlgeschlagen" den konkreten Fehler aus der Oberfläche lesen.
Während eines Importlaufs den PebbleHost-Server möglichst nicht neustarten.

### Bilder mit automatischer Modellwahl

Unter "Bilder & KI-Vision" steht das Bildmodell nun standardmäßig auf
"Automatisch". Brigarde AI prüft über den Live-Katalog
GET https://openrouter.ai/api/v1/images/models, ob dein aktuell eingestelltes
Chatmodell selbst Bilder generieren kann. Falls nicht, prüft sie
**kostenlose Bildmodelle** im aktuellen Katalog.

Falls keines verfügbar ist, wird **kein bezahlter Aufruf ohne Zustimmung**
ausgeführt: Es erscheint ein entsprechender Hinweis. Du kannst im Menü
das Häkchen "Kostenpflichtige Bildgenerierung erlauben" setzen und den
Aufruf zusätzlich bestätigen; die KI wählt dann ein unterstütztes
Bildmodell im Hintergrund. Nach dem Aufruf siehst du die verwendete
Modellkennung und, sofern der Anbieter sie liefert, die Kosten.

**Einschränkung:** Das erspart dir die manuelle Wahl eines zweiten Modells
und nutzt denselben vorhandenen OpenRouter-API-Key, ersetzt aber noch nicht
ein echtes **lokales Bildmodell ohne OpenRouter**. Solche Modelle benötigen
einen separaten GPU-Server und dessen Anbindung; auf PebbleHost Shared
Hosting ist eine Bild-Modell-Inferenz/Training in dieser Größenordnung
nicht vorgesehen. Aktuell gab es laut offizieller OpenRouter-Dokumentation
keine kostenlos nutzbaren Image-API-Modelle; das kann sich ändern.

### Sicherheit und Testbarkeit

Die aktuelle Serveradresse läuft nach den Screenshots weiter unter
unverschlüsseltem HTTP. Für Login, Trainingsdaten und Medien-Uploads
ist **HTTPS dringend erforderlich**. Das Importprotokoll enthält
Dateiname und Zähler, keine API-Keys.

Automatische Tests:
```bash
python check_frontend.py
python -m unittest -v test_pebble test_learning_pipeline test_studio_addons test_chat_attachments test_dataset_uploads
```
