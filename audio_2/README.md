# UbiSysLab – Table Football Feedback (TFF)

Dieses Projekt implementiert ein modulares Audio-Feedback-System für einen Kicker. An jeder Ecke des Tisches ist ein Lautsprecher angebracht, der kontextabhängige Sounds abspielt – gesteuert durch ein Master/Slave-Netzwerk auf Basis des **Raspberry Pi Pico 2W**.

> Hinweis: Bitte beachten Sie die vorhandenen Releases des Projekts, um die verschiedenen Entwicklungsstände zuordnen zu können. Eine Übersicht der Releases findet sich unter: [GitHub Releases](https://github.com/eisenbahnhero/UbiSysLab_TableFootballFeedback/releases).

---

## Autoren:
Justus Krell
<br>
Michael Schmidt
<br>
Maja Köster

## Module

[Circuit-Diagramm](hardware/01_Circuit_diagram.pdf)
[Setup-Diagramm](hardware/02_Setup.pdf)

### TFF Master-Modul

Das Master-Modul übernimmt die zentrale Steuerungslogik des Systems:

- **Soundsteuerung:** Entscheidet, wann welcher Sound an welchem Lautsprecher abgespielt wird.
- **I2C0 (Master):** Sendet Soundbefehle an alle angeschlossenen TFF Slave-Module.
- **I2C1 (Target/Listener):** Nutzt `machine.I2CTarget`, um die Spiel- und Positionsdaten des Ball-Tracking-Systems empfangsorientiert zu übernehmen.
- **WLAN-Access-Point:** Stellt ein Web-Interface bereit, über das Sounds manuell ausgelöst werden können – unabhängig vom Tracking.
- **Eigene Lautsprecher:** Kann zusätzlich selbst Sounds über die angeschlossenen Lautsprecher abspielen.

### TFF Slave-Modul

- **I2C0 (Slave):** Empfängt Soundbefehle vom Master-Modul und spielt die entsprechenden Sounds über die angeschlossenen Lautsprecher ab.

---

## Event-Handling

Die Soundsteuerung im Master ist jetzt ereignisgesteuert und reagiert auf verschiedene Spielsituationen:

- **Idle-Prozess:** Nach einer Inaktivitätsphase werden zufällige Unterhaltungssounds abgespielt, z. B. Grillen-, Awww- oder Laola-Wellen-Sounds.
- **Schneller Schuss:** Wenn die gemessene Ballgeschwindigkeit einen Schwellwert überschreitet, wird ein Jubel-Sound ausgelöst.
- **Torereignis:** Bei einem Tor wird ein Goal-Sound abgespielt und der Spielstand aktualisiert.
- **Hymne bei 2 Toren:** Sobald eine Mannschaft zum ersten Mal zwei Tore erzielt hat, wird die passende Hymne abgespielt.

Damit wird das System nicht nur manuell steuerbar, sondern reagiert auch direkt auf den Spielverlauf.

---

## Hardware-Setup

An jedem TFF-Modul werden zwei Lautsprecher angeschlossen (je eine Ecke des Kickers). Das System besteht aus:

[Setup-Diagramm](hardware/02_Setup.pdf)

## Kommunikation

Das System verwendet bewusst **zwei getrennte I2C-Busse**:

Die Trennung der Busse hat zwei Vorteile:
1. **Erhöhte Reichweite** – Separate Busse reduzieren kapazitive Last.
2. **Entkopplung** – Das TFF-System kann unabhängig vom Ball-Tracking-System entwickelt und getestet werden.

Im aktuellen Aufbau fungiert das TFF-Master-Modul als **Master auf I2C0**, um Soundbefehle an die Slave-Module zu senden. Gleichzeitig wird auf **I2C1** mit `machine.I2CTarget` ein Empfangsmodus für Daten wie Ballposition, Feldgröße und Spielzustand des Ball-Tracking-Systems genutzt. Damit wird die Kommunikation nicht mehr zyklisch per Polling abgefragt, sondern ereignisorientiert bzw. targetseitig übernommen.

---

## Web-Interface

Das Master-Modul öffnet einen **WLAN-Access-Point**. Nach dem Verbinden mit einem Smartphone oder Laptop ist über den Browser ein Web-Interface erreichbar, das folgende Funktionen bietet:

- Manuelles Auslösen von Sounds
- Test des Systems ohne aktives Ball-Tracking
- Interaktive Simulation des Fußballfeldes
- Anpassung der Feldgröße und der Lautstärke

---

## Abhängigkeiten / Verwandte Projekte

- **Ball-Tracking-System** – Liefert über I2C1 die Spielinformationen an das TFF Master-Modul. Dieses Projekt ist bewusst von TFF entkoppelt.
