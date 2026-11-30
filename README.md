# STREET STAR

STREET STAR ist ein browserbasiertes 3D-Open-World-Fahrspiel im Early Access. Die Spielwelt wird prozedural mit Three.js aufgebaut; der Fortschritt wird lokal auf dem verwendeten Gerät gespeichert.

## Starten

Öffne die veröffentlichte Webseite und wähle **SPIEL STARTEN** im Startmenü:

https://hajikamiran30-web.github.io/street-star/

Das Startmenü ist vom eigentlichen Spiel getrennt. HUD, Touch-Steuerung und Spielaktionen werden erst nach dem Start eingeblendet.

## Aktueller Spielumfang

- Prozedurale 3D-Stadt mit Straßennetz, Gebäuden, Fenstern, Eingängen, ausgewählten Balkonen, Dächern und Grünflächen.
- 8 km × 8 km Weltmaßstab (64 km² Kartenfläche), instanzierte Außenbezirke und maßstabsgetreue Kartenprojektion.
- Three.js für 3D-Rendering und Rapier 3D (WASM) für Kollisionen und Hindernis-Sweeps; die Fahrdynamik nutzt einen separaten Arcade-Controller.
- Weltaufbau erst nach Betätigung von „SPIEL STARTEN“; Straßen und Stadt werden in getrennten Arbeitsschritten aufgebaut, damit das Startmenü sofort reagiert.
- Instanzierte Innenstadt-Fassaden und 1-km-Außenbezirks-Chunks reduzieren Draw Calls und ermöglichen Frustum-Culling.
- Fußgängerbewegung mit Gebäudekollision und seitlichem Gleiten an Hindernissen.
- 8.000 × 8.000 Spieleinheiten große Spielwelt mit durchgehendem Straßengitter, zentralem Detail-Stadtgebiet und instanzierten Außenbezirken für mobile Performance.
- 3D-Flughafen mit Flugzeugmodell und Hafenbereich mit Frachtschiff, Containern und Kran.
- Vier zusätzliche CC0-GLB-Modelle aus Kenney-Paketen: Cabrio, Truck, Palme und Hochhaus; werden über Three.js GLTFLoader nach dem Spielstart nachgeladen. Quellen und Lizenzen: [ASSETS.md](./ASSETS.md).
- Fahrbares Fahrzeug mit Verfolger-, Nah- und Cockpitkamera.
- Mobile Touch-Steuerung mit Lenk-Joystick, Gas, Bremse und Rückwärtsgang; Tastatursteuerung am PC.
- Aussteigen, zu Fuß laufen und vier begehbare Immobilien kaufen.
- Garage mit Motor- und Fahrwerks-Upgrades sowie einstellbarer Lenkempfindlichkeit.
- Charakterfarben und Frisur anpassen.
- Kurier- und Taxi-Aufträge, Verkehr, Tag-Nacht-Wechsel, Stadtkarte, Handy-Menü und Offline-Spieltipps.
- Euro, Credits, simuliertes BitKoin und lokaler Spielstand.

## Steuerung

| Aktion | PC | Mobil |
|---|---|---|
| Vorwärts | W / Pfeil hoch | GAS |
| Rückwärts | S / Pfeil runter | RÜCKW. |
| Bremsen | Leertaste | BREMSE |
| Lenken | A/D oder Pfeile | Linker Joystick |
| Interagieren | E | Interagieren-Schaltfläche |
| Pause | Pause-Schaltfläche | Pause-Schaltfläche |

## Technik und Qualität

- Three.js 0.161.0 wird als ES-Modul geladen.
- `npm run check` prüft die JavaScript-Syntax.
- `npm test` führt Regressionstests für die Fahrzeugphysik aus.
- GitHub Actions prüft zusätzlich Startmenü, Spielstart-Sperre, Stadtgröße und mobile Steuerungsbindungen.

## Noch nicht fertig

STREET STAR ist weiterhin ein Ausbau-Prototyp und kein fertiges AAA-Spiel. Noch fehlen unter anderem mehrere vollwertige Fahrzeugmodelle mit Auswahl, weitere hochwertige externe 3D-Assets, fortgeschrittene Fußgänger- und Verkehrs-KI, weitere Aktivitäten und Missionen, umfangreichere Innenräume mit Einrichtung, Flug- und Bootssteuerung, Multiplayer, Cloud-Spielstände und ein echtes verbundenes KI-Backend. Die tatsächliche Bildrate muss auf unterstützten Mobilgeräten gemessen werden; 30 FPS werden nicht pauschal garantiert.
