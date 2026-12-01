# KH-WORLD

KH-WORLD ist ein browserbasiertes 3D-Open-World-Fahrspiel im Early Access. Die Spielwelt wird prozedural mit Three.js aufgebaut; der Fortschritt wird lokal auf dem verwendeten Gerät gespeichert.

## Starten

Öffne die veröffentlichte Webseite und wähle **SPIEL STARTEN** im Startmenü:

https://hajikamiran30-web.github.io/street-star/

Das Startmenü ist vom eigentlichen Spiel getrennt. HUD, Touch-Steuerung und Spielaktionen werden erst nach dem Start eingeblendet.

## Aktueller Spielumfang

- Prozedurale 3D-Stadt mit Straßennetz, Gebäuden, Fenstern, Eingängen, ausgewählten Balkonen, Dächern und Grünflächen.
- Kompakte 2,4 km × 2,4 km Spielwelt (5,76 km²) mit kurzen Fahrwegen, Innenstadt, Küste, kleinem Flughafen und instanzierten Stadtvierteln.
- Three.js für 3D-Rendering und Rapier 3D (WASM) für Kollisionen und Hindernis-Sweeps; die Fahrdynamik nutzt einen separaten Arcade-Controller.
- Weltaufbau erst nach Betätigung von „SPIEL STARTEN“; Straßen und Stadt werden in getrennten Arbeitsschritten aufgebaut, damit das Startmenü sofort reagiert.
- Instanzierte Innenstadt-Fassaden und 600-m-Stadt-Chunks reduzieren Draw Calls und ermöglichen Frustum-Culling.
- Fußgängerbewegung mit Gebäudekollision und seitlichem Gleiten an Hindernissen.
- 2.400 × 2.400 Spieleinheiten große Spielwelt mit durchgehendem Straßengitter und dynamisch geladenen Stadtvierteln für mobile Performance.
- Erweiterter 3D-Flughafen mit langer Startbahn, Taxiwegen, Glas-Terminal, Tower und Flugzeug; Küstenhafen mit Containerstapeln und Kran.
- Küstenmeer, zwei Seen, Sandstrand, 3D-Gebirgskette und Palmenküste.
- CC0-3D-Cabrio als Spieler-Startfahrzeug; zusätzlich werden ausgewählte Sportwagen-, SUV- und Palmenmodelle sowie vier unterschiedliche Skyline-Türme über GLTFLoader nachgeladen. Eine zweite Palmenform ergänzt die Küstenpromenade; prozedurale Ersatzmodelle bleiben bei CDN-Ausfall aktiv. Quellen und Lizenzen: [ASSETS.md](./ASSETS.md).
- Fahrbares Fahrzeug mit Verfolger-, Nah- und Cockpitkamera.
- Mobile Touch-Steuerung mit Lenk-Joystick, Gas, Bremse und Rückwärtsgang; Tastatursteuerung am PC.
- Aussteigen, zu Fuß laufen und acht kaufbare Immobilien mit betretbaren Innenräumen.
- Warnblinker, Cockpitkamera und mobiles Bug-Reporting über GitHub Issues.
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

KH-WORLD ist weiterhin ein Ausbau-Prototyp und kein fertiges AAA-Spiel. Noch fehlen unter anderem eine vollständige Fahrzeugauswahl mit individuellen Fahrphysikprofilen, fortgeschrittene Fußgänger- und Verkehrs-KI, Flug- und Bootssteuerung, Multiplayer, Cloud-Spielstände und ein echtes verbundenes KI-Backend. Die 3D-Modelle werden über ein externes CDN geladen; ohne Verbindung bleiben die prozeduralen Ersatzmodelle aktiv. Die tatsächliche Bildrate muss auf unterstützten Mobilgeräten gemessen werden; 30 FPS werden nicht pauschal garantiert.
