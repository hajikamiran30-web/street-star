# STREET STAR – 3D asset sources

The game uses original procedural geometry plus optional GLB models loaded through Three.js GLTFLoader. The GLB files are loaded at runtime from the public Hidencod/tge-assets mirror of Kenney packs.

## CC0-1.0 models currently used

- `packs/prototype-kit/vehicle-convertible.glb` — player starter convertible (loaded as the drivable player visual)
- `packs/car-kit/sedan-sports.glb` — sports sedan props
- `packs/car-kit/suv-luxury.glb` — luxury SUV props
- `packs/car-kit/hatchback-sports.glb` — sports hatchback props
- `packs/car-kit/truck.glb` — utility truck
- `packs/car-kit/taxi.glb` — taxi vehicle
- `packs/nature-kit/tree-palmdetailedtall.glb` — detailed tall palms
- `packs/nature-kit/tree-palmbend.glb` — curved palms
- `packs/city-kit-commercial/building-skyscraper-a.glb` — landmark tower
- `packs/city-kit-commercial/building-skyscraper-c.glb` — landmark tower
- `packs/city-kit-commercial/building-skyscraper-d.glb` — landmark tower
- `packs/city-kit-commercial/building-skyscraper-e.glb` — landmark tower

Models are downloaded once per type and cloned into multiple placements. Four procedural building positions are reserved for the GLB skyline. If a CDN asset fails, procedural fallback geometry remains available.

## License and credits

The source catalogue identifies the selected Kenney packs as **CC0-1.0**. CC0 does not require attribution, but credit is recorded here for clarity.

Source catalogue: https://github.com/Hidencod/tge-assets/blob/main/catalog.json

Original creator and pack pages:
- https://kenney.nl/assets/car-kit
- https://kenney.nl/assets/nature-kit
- https://kenney.nl/assets/city-kit-commercial

## Rendering and physics

- Three.js 0.161.0 — WebGL rendering, InstancedMesh city blocks, GLTFLoader and chunked geometry.
- Rapier 3D 0.21.0 — collision queries and character/vehicle obstacle controllers.
- STREET STAR vehicle controller — arcade driving model tuned for touch devices.
