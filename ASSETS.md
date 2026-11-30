# STREET STAR – 3D asset sources

The game uses original procedural geometry plus optional GLB models loaded through Three.js GLTFLoader.

## Third-party CC0 models

The following GLB models are from the Kenney asset packs mirrored in the public `Hidencod/tge-assets` repository. The catalog marks each selected pack as **CC0-1.0**:

- `prototype-kit/vehicle-convertible.glb` — display vehicle
- `car-kit/truck.glb` — utility truck
- `nature-kit/tree-palm.glb` — harbour palm
- `city-kit-commercial/building-skyscraper-a.glb` — skyline landmark

Source catalogue: https://github.com/Hidencod/tge-assets/blob/main/catalog.json

Original creator and pack pages:
- https://kenney.nl/assets/prototype-kit
- https://kenney.nl/assets/car-kit
- https://kenney.nl/assets/nature-kit
- https://kenney.nl/assets/city-kit-commercial

Kenney assets are released under CC0-1.0 according to the source catalogue. Attribution is not required by CC0, but credit is recorded here for clarity. Models are loaded from the jsDelivr mirror at runtime; if the mirror is unavailable, the procedural game geometry remains as fallback.

## Tools and engines

- Three.js 0.161.0 — WebGL rendering, instancing, chunk culling and GLTFLoader.
- Rapier 3D 0.21.0 — collision queries and character/vehicle obstacle controllers.
- STREET STAR vehicle controller — arcade driving model tuned for touch devices.
