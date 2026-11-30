STREET STAR — Compact Mobile Driving Simulator

The playable world is now 2.4 km × 2.4 km (5.76 km²), with a compact city, coast, small airport, port and nearby districts. External 3D model requests have been reduced to five selected models for lighter mobile loading.

Live build:
https://hajikamiran30-web.github.io/street-star/

CURRENT PLAYABLE SYSTEMS
- CarX-inspired mobile layout: steering control on the left; separate GAS, BREMSE and RÜCKWÄRTS pedals on the right, with pointer capture and keyboard support.
- Drivable fictional performance sedan with follow, close and cockpit-style camera modes.
- Testable vehicle-physics module with forward/reverse direction aligned to the visible car nose, separate brake-to-stop and reverse gear request, speed-sensitive bicycle-model steering, rolling resistance, throttle response and front-wheel steering animation.
- Regression tests cover forward direction, reverse direction, braking, left/right steering and coasting; GitHub Actions runs them on pushes and pull requests.
- Procedural city district with roads, sidewalks, street lamps, parks, building facades and ambient boulevard traffic.
- Continuous day/evening/night lighting and sky-color cycle.
- Functional garage with saved engine/handling upgrades and adjustable steering sensitivity; upgrades spend euros and change acceleration, top speed, braking and steering response.
- Character customization: change jacket, trousers, hair color and hairstyle; choices are saved locally.
- City map overlay with player position and airport/harbour landmarks.
- Phone hub with shortcuts to map, jobs, character and garage; includes a clearly labeled offline guide, not a connected generative AI.
- Two one-time jobs (courier and taxi) with target rings, euro/credit rewards and locally saved completion state.
- Ambient traffic reacts to nearby player vehicles with basic following and soft collision response.
- Mobile performance preset reduces antialiasing, pixel ratio and shadow-map resolution on narrow screens.
- Four purchasable homes: City Loft, Townhouse, Sunset Villa and Skyline Penthouse.
- Exit the car, walk to a property, inspect and purchase it, then enter a furnished first-person home interior.
- Local browser save for wallet, property ownership, first mission, jobs, garage upgrades and avatar customization (device/browser only; not cloud sync).
- GitHub Actions quality pipeline checks JavaScript syntax and required mobile-control bindings on pushes and pull requests.
- In-game balances: euros, credits and simulated BitKoin. BitKoin is fictional game currency, not a real crypto asset.

CONTROLS
Mobile:
- Left analogue steering control: left/right steer while driving; turn and walk while on foot. The car's nose points toward -Z, and forward motion follows that direction.
- Right GAS pedal: accelerate forward in the direction the car is facing.
- Right BREMSE pedal: slows the car to a full stop.
- Right RÜCKW. pedal: first slows forward motion, then engages reverse; it never accelerates forward.
- AUSSTEIGEN / EINSTEIGEN: switch between car and on-foot mode.
- E / INTERAGIEREN: inspect or enter a property while nearby.
- Garage: buy up to three engine and handling upgrades with euros; tune steering sensitivity and save settings locally.
- Character: customize jacket, trousers, hair color and hairstyle.
- Jobs: start courier or taxi orders and drive to the matching colored target ring.
- Map/phone: open the city map, inspect your position and use the offline guide.
- Camera button: switch camera; pause button: pause/resume.

Keyboard:
- W / Arrow Up: accelerate or walk forward.
- S / Arrow Down: request reverse or walk backward.
- Space: brake to a full stop.
- A/D or Arrow Left/Right: steer or turn.
- E: interact.
- Escape: close property panels.

PUBLISHING
GitHub Pages serves index.html from the main branch root:
https://hajikamiran30-web.github.io/street-star/

IMPORTANT STATUS
This is an actively evolving browser prototype, not a finished AAA or photorealistic game. The city, vehicle and interiors are procedural placeholder geometry. Traffic is simple ambient movement, not a full traffic simulation. The current build now has a separate, regression-tested arcade vehicle controller, but it is not a full rigid-body simulator with tyre contact patches or suspension simulation. It does not yet include the complete planned vehicle catalogue, licensed high-detail 3D assets, advanced vehicle physics, full character creator/clothing, furniture placement, aircraft, boats, full pedestrian/NPC AI, multiplayer, cloud accounts/saves, or a connected generative AI assistant. The automated pipeline currently runs code-quality checks; it does not autonomously rewrite or publish game features. Those systems need to be built and tested in separate milestones. Visual quality and frame rate depend on the device and browser.

NEXT DEVELOPMENT MILESTONES
1. Replace placeholder geometry with optimized, licensed high-quality 3D assets and physically based materials.
2. Build a proper vehicle controller with suspension, wheel contact, drivetrain, traction, collisions and tuned mobile assists.
3. Build persistent garage, multiple vehicle classes and customization.
4. Add a complete character controller, avatar customization and NPC/pedestrian systems.
5. Expand properties into fully enterable homes with furnishing and storage.
6. Implement jobs, races, delivery/taxi/transport activities, progression and balanced economy.
7. Add aircraft, helicopters, boats, airport/harbour gameplay and world events.
8. Add cloud-backed accounts/saves, accessibility, performance profiling and device QA.

Three.js is loaded from jsDelivr. The game is designed mobile-first; the current version has not yet been runtime-tested on every iPhone or Android device.