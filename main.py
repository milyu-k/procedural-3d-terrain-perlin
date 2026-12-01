import math
import glfw
import moderngl
import numpy as np

from hud import render_hud_rgba
from shaders import (
    BIOME_NAMES,
    HORIZON_COLOR,
    HUD_FS,
    HUD_VS,
    SKY_FS,
    SKY_VS,
    TERRAIN_FS,
    TERRAIN_VS,
    WATER_FS,
    WATER_VS,
    ZENITH_COLOR,
)
from terrain import (
    build_sky_sphere,
    build_terrain_mesh,
    build_water_disc,
    look_at_col_major,
    perspective_col_major,
)

INITIAL_SEED = 1337
INITIAL_OCTAVES = 6
INITIAL_SCALE = 60.0
INITIAL_HEIGHT_SCALE = 36.0
INITIAL_BIOME = 0
INITIAL_FOG = True


def main():
    if not glfw.init():
        raise RuntimeError("Unsuccessfull initialization of GLFW")

    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, glfw.TRUE)

    win_w, win_h = 1280, 800
    window = glfw.create_window(win_w, win_h, "Procedural terrain - Perlin Noise", None, None)
    if not window:
        glfw.terminate()
        raise RuntimeError("Couldn't open the window")

    glfw.make_context_current(window)
    ctx = moderngl.create_context()
    ctx.enable(moderngl.DEPTH_TEST | moderngl.BLEND)
    ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA

    grid_w, grid_d = 500, 500
    cell_size = 0.36
    water_norm = 0.28

    seed = INITIAL_SEED
    octaves = INITIAL_OCTAVES
    noise_scale = INITIAL_SCALE
    height_scale = INITIAL_HEIGHT_SCALE
    biome = INITIAL_BIOME
    fog_enabled = INITIAL_FOG

    island_radius = (grid_w - 1) * cell_size * 0.5
    water_radius = 550.0

    def current_water_y() -> float:
        return water_norm * height_scale

    sun_dir = np.array([0.65, 0.65, 0.40], dtype=np.float32)
    sun_dir /= np.linalg.norm(sun_dir)

    sky_verts, sky_idxs = build_sky_sphere(radius=520.0, lat_steps=24, lon_steps=48)
    sky_prog = ctx.program(vertex_shader=SKY_VS, fragment_shader=SKY_FS)
    sky_vbo = ctx.buffer(sky_verts.tobytes())
    sky_ibo = ctx.buffer(sky_idxs.tobytes())
    sky_vao = ctx.vertex_array(sky_prog, [(sky_vbo, "3f", "in_pos")], index_buffer=sky_ibo)
    sky_prog["u_sun_dir"].write(sun_dir.tobytes())
    sky_prog["u_horizon_col"].value = HORIZON_COLOR
    sky_prog["u_zenith_col"].value = ZENITH_COLOR

    verts, idxs = build_terrain_mesh(
        grid_w, grid_d, cell_size, height_scale, noise_scale, octaves, seed, biome
    )

    t_prog = ctx.program(vertex_shader=TERRAIN_VS, fragment_shader=TERRAIN_FS)
    vbo = ctx.buffer(verts.tobytes())
    ibo = ctx.buffer(idxs.tobytes())
    terrain_vao = ctx.vertex_array(
        t_prog,
        [(vbo, "3f 3f 1f", "in_pos", "in_normal", "in_h")],
        index_buffer=ibo,
    )
    t_prog["u_island_radius"].value = float(island_radius)
    t_prog["u_horizon_col"].value = HORIZON_COLOR
    t_prog["u_water_h"].value = water_norm
    t_prog["u_water_world_y"].value = float(current_water_y())
    t_prog["u_sun_dir"].write(sun_dir.tobytes())

    w_verts, w_idxs = build_water_disc(water_radius, current_water_y(), segments=160)
    w_prog = ctx.program(vertex_shader=WATER_VS, fragment_shader=WATER_FS)
    w_vbo = ctx.buffer(w_verts.tobytes())
    w_ibo = ctx.buffer(w_idxs.tobytes())
    water_vao = ctx.vertex_array(w_prog, [(w_vbo, "3f", "in_pos")], index_buffer=w_ibo)
    w_prog["u_island_radius"].value = float(island_radius)
    w_prog["u_horizon_col"].value = HORIZON_COLOR
    w_prog["u_sun_dir"].write(sun_dir.tobytes())

    hud_prog = ctx.program(vertex_shader=HUD_VS, fragment_shader=HUD_FS)
    hud_quad = np.array(
        [
            0.0, 0.0, 0.0, 1.0,
            1.0, 0.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 0.0,
            0.0, 0.0, 0.0, 1.0,
            1.0, 1.0, 1.0, 0.0,
            0.0, 1.0, 0.0, 0.0,
        ],
        dtype=np.float32,
    )
    hud_vbo = ctx.buffer(hud_quad.tobytes())
    hud_vao = ctx.vertex_array(hud_prog, [(hud_vbo, "2f 2f", "in_pos", "in_uv")])

    tex_w, tex_h, hud_bytes = render_hud_rgba([])
    hud_tex = ctx.texture((tex_w, tex_h), 4, hud_bytes)
    hud_tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
    hud_prog["u_tex"].value = 0

    target = np.array([0.0, current_water_y() + 3.0, 0.0], dtype=np.float32)
    orbit_yaw = 0.78
    orbit_pitch = 0.42
    orbit_dist = 135.0

    scroll_delta = 0.0

    def on_scroll(_win, _xoff, yoff):
        nonlocal scroll_delta
        scroll_delta += float(yoff)

    glfw.set_scroll_callback(window, on_scroll)

    dragging = False
    last_cursor = (0.0, 0.0)

    prev_keys = {
        glfw.KEY_R: False,
        glfw.KEY_B: False,
        glfw.KEY_F: False,
        glfw.KEY_UP: False,
        glfw.KEY_DOWN: False,
        glfw.KEY_O: False,
        glfw.KEY_P: False,
        glfw.KEY_MINUS: False,
        glfw.KEY_EQUAL: False,
    }

    needs_rebuild = False
    needs_hud_update = True
    prev_time = glfw.get_time()

    def pressed_once(key_code: int) -> bool:
        curr = glfw.get_key(window, key_code) == glfw.PRESS
        was = prev_keys[key_code]
        prev_keys[key_code] = curr
        return curr and not was

    while not glfw.window_should_close(window):
        now = glfw.get_time()
        dt = min(now - prev_time, 0.05)
        prev_time = now

        glfw.poll_events()
        if glfw.get_key(window, glfw.KEY_ESCAPE) == glfw.PRESS:
            break

        if pressed_once(glfw.KEY_R):
            seed = (seed % 90000) + 1000
            needs_rebuild = True
            needs_hud_update = True

        if pressed_once(glfw.KEY_B):
            biome = (biome + 1) % len(BIOME_NAMES)
            needs_rebuild = True
            needs_hud_update = True

        if pressed_once(glfw.KEY_F):
            fog_enabled = not fog_enabled
            needs_hud_update = True

        if pressed_once(glfw.KEY_UP):
            height_scale = min(80.0, round(height_scale + 4.0, 1))
            needs_rebuild = True
            needs_hud_update = True

        if pressed_once(glfw.KEY_DOWN):
            height_scale = max(8.0, round(height_scale - 4.0, 1))
            needs_rebuild = True
            needs_hud_update = True

        if pressed_once(glfw.KEY_O):
            octaves = max(1, octaves - 1)
            needs_rebuild = True
            needs_hud_update = True

        if pressed_once(glfw.KEY_P):
            octaves = min(9, octaves + 1)
            needs_rebuild = True
            needs_hud_update = True

        if pressed_once(glfw.KEY_MINUS):
            noise_scale = max(15.0, round(noise_scale - 5.0, 1))
            needs_rebuild = True
            needs_hud_update = True

        if pressed_once(glfw.KEY_EQUAL):
            noise_scale = min(140.0, round(noise_scale + 5.0, 1))
            needs_rebuild = True
            needs_hud_update = True

        if scroll_delta != 0.0:
            orbit_dist = max(45.0, min(320.0, orbit_dist - scroll_delta * 7.0))
            scroll_delta = 0.0

        if glfw.get_key(window, glfw.KEY_Z) == glfw.PRESS:
            orbit_dist = max(45.0, orbit_dist - 60.0 * dt)
        if glfw.get_key(window, glfw.KEY_X) == glfw.PRESS:
            orbit_dist = min(320.0, orbit_dist + 60.0 * dt)

        mouse_left = glfw.get_mouse_button(window, glfw.MOUSE_BUTTON_LEFT) == glfw.PRESS
        cx, cy = glfw.get_cursor_pos(window)
        if mouse_left and not dragging:
            dragging = True
            last_cursor = (cx, cy)
        elif not mouse_left:
            dragging = False
        elif dragging:
            dx = cx - last_cursor[0]
            dy = cy - last_cursor[1]
            last_cursor = (cx, cy)
            sensitivity = 0.0022
            orbit_yaw += dx * sensitivity
            orbit_pitch = max(0.08, min(1.38, orbit_pitch + dy * sensitivity))

        if needs_rebuild:
            verts, idxs = build_terrain_mesh(
                grid_w, grid_d, cell_size, height_scale, noise_scale, octaves, seed, biome
            )
            vbo.orphan(verts.nbytes)
            vbo.write(verts.tobytes())
            ibo.orphan(idxs.nbytes)
            ibo.write(idxs.tobytes())

            wy = current_water_y()
            t_prog["u_water_world_y"].value = float(wy)
            new_w_verts, _ = build_water_disc(water_radius, wy, segments=160)
            w_vbo.orphan(new_w_verts.nbytes)
            w_vbo.write(new_w_verts.tobytes())
            target[1] = wy + 3.0
            needs_rebuild = False

        if needs_hud_update:
            fog_str = "ON " if fog_enabled else "OFF"
            biome_fixed = f"{BIOME_NAMES[biome]:<15}"
            lines = [
                f"SEED: {seed:05d}   |   BIOME [B]: {biome_fixed}   |   FOG [F]: {fog_str}",
                f"HEIGHT [UP/DN]: {height_scale:05.1f}   |   OCTAVES [O/P]: {octaves}   |   SCALE [-/=]: {noise_scale:05.1f}",
                "R: NEW SEED    |   MOUSE DRAG: ORBIT    |   SCROLL/Z/X: ZOOM",
            ]
            tex_w, tex_h, rgba_bytes = render_hud_rgba(lines, scale=2)
            hud_tex.release()
            hud_tex = ctx.texture((tex_w, tex_h), 4, rgba_bytes)
            hud_tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
            needs_hud_update = False

        cam_pos = np.array(
            [
                target[0] + orbit_dist * math.cos(orbit_pitch) * math.cos(orbit_yaw),
                target[1] + orbit_dist * math.sin(orbit_pitch),
                target[2] + orbit_dist * math.cos(orbit_pitch) * math.sin(orbit_yaw),
            ],
            dtype=np.float32,
        )

        fb_w, fb_h = glfw.get_framebuffer_size(window)
        aspect = max(fb_w / max(fb_h, 1), 0.1)
        ctx.viewport = (0, 0, fb_w, fb_h)
        ctx.clear(*HORIZON_COLOR, 1.0)

        view = look_at_col_major(cam_pos, target, np.array([0.0, 1.0, 0.0], dtype=np.float32))
        proj = perspective_col_major(48.0, aspect, 0.2, 800.0)

        ctx.depth_mask = False
        sky_view = look_at_col_major(
            np.zeros(3, dtype=np.float32),
            target - cam_pos,
            np.array([0.0, 1.0, 0.0], dtype=np.float32),
        )
        sky_prog["u_view"].write(sky_view.tobytes())
        sky_prog["u_proj"].write(proj.tobytes())
        sky_vao.render()
        ctx.depth_mask = True

        t_prog["u_view"].write(view.tobytes())
        t_prog["u_proj"].write(proj.tobytes())
        t_prog["u_cam_pos"].write(cam_pos.tobytes())
        t_prog["u_biome"].value = biome
        t_prog["u_fog_enabled"].value = fog_enabled
        terrain_vao.render()

        w_prog["u_view"].write(view.tobytes())
        w_prog["u_proj"].write(proj.tobytes())
        w_prog["u_cam_pos"].write(cam_pos.tobytes())
        w_prog["u_time"].value = float(now)
        w_prog["u_biome"].value = biome
        w_prog["u_fog_enabled"].value = fog_enabled
        water_vao.render()

        ctx.disable(moderngl.DEPTH_TEST)
        hud_tex.use(location=0)
        size_ndc_x = (tex_w / max(fb_w, 1)) * 2.0
        size_ndc_y = (tex_h / max(fb_h, 1)) * 2.0
        pad_ndc_x = (14.0 / max(fb_w, 1)) * 2.0
        pad_ndc_y = (14.0 / max(fb_h, 1)) * 2.0
        hud_prog["u_offset"].value = (-1.0 + pad_ndc_x, 1.0 - pad_ndc_y - size_ndc_y)
        hud_prog["u_size"].value = (size_ndc_x, size_ndc_y)
        hud_vao.render()
        ctx.enable(moderngl.DEPTH_TEST)

        glfw.swap_buffers(window)

    glfw.terminate()


if __name__ == "__main__":
    main()