# Procedural 3D Terrain with Perlin Noise

Interactive real-time 3D terrain generator and renderer built with **Python**, **NumPy**, **GLFW**, and **ModernGL** (OpenGL 3.3 Core).

## Features
- **Procedural Heightmap:** 2D Perlin noise combined with fractional Brownian motion (fBm), ridged noise, island falloff, and normal calculation from height data.
- **Biomes & Shaders:** Real-time switching between `FOREST`, `DESERT`, and `ROCKY MOUNTAINS` with slope/height material blending, surface micro-relief, animated water, sky gradient, and toggleable distance fog.
- **Interactive Camera & HUD:** Orbit camera with mouse drag and zoom, plus an on-screen HUD showing current terrain parameters.

## Project Structure
- `main.py` — GLFW window, ModernGL context, input handling, and render loop.
- `terrain.py` — noise and heightmap generation, normals, meshes (terrain, water, sky), and camera/projection matrices.
- `hud.py` — `7x9` bitmap font and RGBA HUD texture rendering.
- `shaders/` — GLSL vertex/fragment shaders and color presets (`sky.py`, `terrain.py`, `water.py`, `hud.py`).

## Installation & Run

    pip install numpy moderngl glfw
    python main.py

## Controls

| Key / Input | Action |
| :--- | :--- |
| `R` | Generate a new seed |
| `B` | Cycle biome (`FOREST`, `DESERT`, `ROCKY MOUNTAINS`) |
| `F` | Toggle distance fog |
| `UP` / `DOWN` | Adjust height scale |
| `O` / `P` | Adjust number of octaves |
| `-` / `=` | Adjust noise scale |
| Left Mouse Drag | Orbit camera |
| Scroll / `Z` / `X` | Zoom in / out |
| `ESC` | Exit |