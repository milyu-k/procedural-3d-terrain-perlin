import math
import numpy as np


def fade(t: np.ndarray) -> np.ndarray:
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def lerp(a: np.ndarray, b: np.ndarray, t: np.ndarray) -> np.ndarray:
    return a + t * (b - a)


def perlin_octave_2d(
    xs: np.ndarray,
    ys: np.ndarray,
    grad_x: np.ndarray,
    grad_y: np.ndarray,
    perm: np.ndarray,
    frequency: float,
) -> np.ndarray:
    fx = xs * frequency
    fy = ys * frequency

    x0 = np.floor(fx).astype(np.int32) & 255
    y0 = np.floor(fy).astype(np.int32) & 255
    x1 = (x0 + 1) & 255
    y1 = (y0 + 1) & 255

    tx = fx - np.floor(fx)
    ty = fy - np.floor(fy)

    u = fade(tx)
    v = fade(ty)

    aa = perm[perm[x0] + y0]
    ab = perm[perm[x0] + y1]
    ba = perm[perm[x1] + y0]
    bb = perm[perm[x1] + y1]

    d_aa = grad_x[aa] * tx + grad_y[aa] * ty
    d_ba = grad_x[ba] * (tx - 1.0) + grad_y[ba] * ty
    d_ab = grad_x[ab] * tx + grad_y[ab] * (ty - 1.0)
    d_bb = grad_x[bb] * (tx - 1.0) + grad_y[bb] * (ty - 1.0)

    x1_lerp = lerp(d_aa, d_ba, u)
    x2_lerp = lerp(d_ab, d_bb, u)
    return lerp(x1_lerp, x2_lerp, v)


def generate_realistic_heightmap(
    width: int,
    depth: int,
    scale: float,
    octaves: int,
    seed: int,
    biome: int,
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    angles = rng.uniform(0.0, 2.0 * np.pi, size=256)
    grad_x = np.cos(angles)
    grad_y = np.sin(angles)

    perm = np.arange(256, dtype=np.int32)
    rng.shuffle(perm)
    perm = np.concatenate([perm, perm])

    ys, xs = np.mgrid[0:depth, 0:width].astype(np.float64)

    fbm = np.zeros((depth, width), dtype=np.float64)
    ridges = np.zeros((depth, width), dtype=np.float64)

    amp = 1.0
    freq = 1.0 / max(scale, 5.0)
    persistence = 0.56
    lacunarity = 2.0
    amp_sum = 0.0

    for i in range(octaves):
        effective_freq = min(freq, 0.42)
        n = perlin_octave_2d(xs, ys, grad_x, grad_y, perm, effective_freq)

        nyquist_attenuation = 1.0 if freq <= 0.42 else max(0.05, 0.42 / freq)
        w_amp = amp * nyquist_attenuation

        fbm += n * w_amp

        ridge = 1.0 - np.abs(n)
        ridge = ridge * ridge
        ridge_boost = 1.15 if i >= 4 else 0.85
        ridges += ridge * (w_amp * ridge_boost)

        amp_sum += w_amp
        amp *= persistence
        freq *= lacunarity

    fbm_norm = np.clip((fbm / max(amp_sum, 1e-6)) * 0.5 + 0.5, 0.0, 1.0)
    ridge_norm = np.clip(ridges / max(amp_sum, 1e-6), 0.0, 1.0)

    macro_noise = perlin_octave_2d(xs, ys, grad_x, grad_y, perm, 1.0 / max(scale * 2.2, 18.0))
    macro_norm = np.clip(macro_noise * 0.5 + 0.5, 0.0, 1.0)

    if biome == 0:
        combined = np.clip(fbm_norm * 0.58 + ridge_norm * 0.52 + (macro_norm - 0.5) * 0.24, 0.0, 1.0)
        exp_pow = 1.05
    elif biome == 1:
        combined = np.clip(fbm_norm * 0.84 + ridge_norm * 0.12 + (macro_norm - 0.5) * 0.16, 0.0, 1.0)
        exp_pow = 1.0
    else:
        combined = np.clip(fbm_norm * 0.34 + ridge_norm * 0.92 + (macro_norm - 0.5) * 0.22, 0.0, 1.0)
        exp_pow = 1.15

    nx = (xs / max(width - 1, 1)) * 2.0 - 1.0
    nz = (ys / max(depth - 1, 1)) * 2.0 - 1.0
    r_norm = np.sqrt(nx * nx + nz * nz)

    edge_dist = np.clip(r_norm + (0.5 - macro_norm) * 0.32, 0.0, 2.0)
    soft_mask = np.clip(1.0 - np.power(edge_dist / 0.95, 1.75), 0.0, 1.0)
    soft_mask = soft_mask * soft_mask * (3.0 - 2.0 * soft_mask)

    height = -0.15 + (np.power(combined, exp_pow) * 1.05 + 0.22) * soft_mask
    height = np.nan_to_num(height, nan=0.0)
    return np.clip(height, -0.15, 1.0)


def compute_smooth_normals(heights_world: np.ndarray, cell_size: float) -> np.ndarray:
    padded = np.pad(heights_world, 1, mode="edge")
    smoothed = (
        0.5 * padded[:-2, :-2] + 1.0 * padded[:-2, 1:-1] + 0.5 * padded[:-2, 2:]
        + 1.0 * padded[1:-1, :-2] + 8.0 * padded[1:-1, 1:-1] + 1.0 * padded[1:-1, 2:]
        + 0.5 * padded[2:, :-2] + 1.0 * padded[2:, 1:-1] + 0.5 * padded[2:, 2:]
    ) / 14.0

    dz, dx = np.gradient(smoothed, cell_size, cell_size)
    nx = -dx * 1.25
    ny = np.ones_like(smoothed)
    nz = -dz * 1.25
    length = np.sqrt(nx * nx + ny * ny + nz * nz)
    length = np.where(length == 0.0, 1.0, length)
    return np.stack([nx / length, ny / length, nz / length], axis=-1).astype(np.float32)


def build_terrain_mesh(
    grid_w: int,
    grid_d: int,
    cell_size: float,
    height_scale: float,
    noise_scale: float,
    octaves: int,
    seed: int,
    biome: int,
):
    h_norm = generate_realistic_heightmap(grid_w, grid_d, noise_scale, octaves, seed, biome)
    y_world = (h_norm * height_scale).astype(np.float32)
    normals = compute_smooth_normals(y_world, cell_size)

    zs, xs = np.mgrid[0:grid_d, 0:grid_w].astype(np.float32)
    x_world = (xs - (grid_w - 1) * 0.5) * cell_size
    z_world = (zs - (grid_d - 1) * 0.5) * cell_size

    vertices = np.stack(
        [
            x_world,
            y_world,
            z_world,
            normals[..., 0],
            normals[..., 1],
            normals[..., 2],
            h_norm.astype(np.float32),
        ],
        axis=-1,
    ).reshape(-1, 7)

    idx = np.arange(grid_w * grid_d, dtype=np.uint32).reshape(grid_d, grid_w)
    i00 = idx[:-1, :-1]
    i10 = idx[:-1, 1:]
    i11 = idx[1:, 1:]
    i01 = idx[1:, :-1]

    tri1 = np.stack([i00, i01, i11], axis=-1)
    tri2 = np.stack([i00, i11, i10], axis=-1)
    indices = np.concatenate([tri1, tri2], axis=-2).reshape(-1).astype(np.uint32)

    return vertices.astype(np.float32), indices


def build_water_disc(radius: float, y_level: float, segments: int = 160):
    angles = np.linspace(0.0, 2.0 * np.pi, segments, endpoint=False, dtype=np.float32)
    ring_x = np.cos(angles) * radius
    ring_z = np.sin(angles) * radius

    center = np.array([[0.0, y_level, 0.0]], dtype=np.float32)
    ring = np.stack([ring_x, np.full_like(ring_x, y_level), ring_z], axis=-1)
    verts = np.vstack([center, ring]).astype(np.float32)

    idxs = []
    for i in range(1, segments + 1):
        nxt = 1 if i == segments else i + 1
        idxs.extend([0, nxt, i])
    return verts, np.array(idxs, dtype=np.uint32)


def build_sky_sphere(radius: float = 520.0, lat_steps: int = 24, lon_steps: int = 48):
    verts = []
    idxs = []
    for i in range(lat_steps + 1):
        v = i / lat_steps
        phi = v * math.pi * 0.5
        y = math.sin(phi) * radius
        r_xz = math.cos(phi) * radius
        for j in range(lon_steps + 1):
            u = j / lon_steps
            theta = u * 2.0 * math.pi
            x = math.cos(theta) * r_xz
            z = math.sin(theta) * r_xz
            verts.append((x, y, z))

    stride = lon_steps + 1
    for i in range(lat_steps):
        for j in range(lon_steps):
            a = i * stride + j
            b = a + 1
            c = (i + 1) * stride + j
            d = c + 1
            idxs.extend([a, c, b, b, c, d])

    return np.array(verts, dtype=np.float32), np.array(idxs, dtype=np.uint32)


def look_at_col_major(eye: np.ndarray, target: np.ndarray, up: np.ndarray) -> np.ndarray:
    f = target - eye
    f = f / np.linalg.norm(f)
    s = np.cross(f, up)
    s = s / np.linalg.norm(s)
    u = np.cross(s, f)

    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0], m[0, 1], m[0, 2] = s[0], u[0], -f[0]
    m[1, 0], m[1, 1], m[1, 2] = s[1], u[1], -f[1]
    m[2, 0], m[2, 1], m[2, 2] = s[2], u[2], -f[2]
    m[3, 0] = -float(np.dot(s, eye))
    m[3, 1] = -float(np.dot(u, eye))
    m[3, 2] = float(np.dot(f, eye))
    m[3, 3] = 1.0
    return m


def perspective_col_major(fov_deg: float, aspect: float, near: float, far: float) -> np.ndarray:
    f = 1.0 / math.tan(math.radians(fov_deg) * 0.5)
    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = -1.0
    m[3, 2] = (2.0 * far * near) / (near - far)
    return m