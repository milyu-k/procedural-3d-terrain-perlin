BIOME_NAMES = ["FOREST", "DESERT", "ROCKY MOUNTAINS"]

TERRAIN_VS = """
#version 330
in vec3 in_pos;
in vec3 in_normal;
in float in_h;

uniform mat4 u_proj;
uniform mat4 u_view;

out vec3 v_world_pos;
out vec3 v_normal;
out float v_h;

void main() {
    v_world_pos = in_pos;
    v_normal = normalize(in_normal);
    v_h = in_h;
    gl_Position = u_proj * u_view * vec4(in_pos, 1.0);
}
"""

TERRAIN_FS = """
#version 330
in vec3 v_world_pos;
in vec3 v_normal;
in float v_h;

uniform vec3 u_sun_dir;
uniform vec3 u_cam_pos;
uniform float u_water_h;
uniform float u_water_world_y;
uniform int u_biome;
uniform bool u_fog_enabled;
uniform float u_island_radius;
uniform vec3 u_horizon_col;

out vec4 fragColor;

float hash21_clean(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

float smooth_noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float a = hash21_clean(i);
    float b = hash21_clean(i + vec2(1.0, 0.0));
    float c = hash21_clean(i + vec2(0.0, 1.0));
    float d = hash21_clean(i + vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float micro_height(vec2 p) {
    float sum = 0.0;
    float amp = 0.5;
    mat2 rot = mat2(0.80, -0.60, 0.60, 0.80);
    for (int i = 0; i < 4; i++) {
        sum += amp * smooth_noise(p);
        p = rot * p * 2.12;
        amp *= 0.5;
    }
    return sum;
}

void main() {
    if (v_world_pos.y < u_water_world_y - 0.12) {
        discard;
    }

    float radial_ratio = length(v_world_pos.xz) / max(u_island_radius, 1.0);
    if (radial_ratio > 1.05) {
        discard;
    }

    vec2 p_base = v_world_pos.xz * 0.45;
    float eps = 0.08;
    float h0 = micro_height(p_base);
    float hx = micro_height(p_base + vec2(eps, 0.0));
    float hz = micro_height(p_base + vec2(0.0, eps));

    float dhdx = (hx - h0) / eps;
    float dhdz = (hz - h0) / eps;

    float h_broad = smooth_noise(v_world_pos.xz * 0.08);
    float detail = (h0 * 0.6 + h_broad * 0.4 - 0.5) * 0.05;

    float upness = clamp(v_normal.y, 0.0, 1.0);
    float steep = 1.0 - upness;

    vec3 col = vec3(0.2, 0.5, 0.2);

    if (u_biome == 0) {
        vec3 wet_sand = vec3(0.56, 0.49, 0.34);
        vec3 beach_sand = vec3(0.82, 0.74, 0.53);
        vec3 forest_deep = vec3(0.13, 0.36, 0.13);
        vec3 forest_lush = vec3(0.22, 0.50, 0.17);
        vec3 rock = vec3(0.41, 0.39, 0.37);
        vec3 snow = vec3(0.95, 0.97, 1.00);

        col = mix(wet_sand, beach_sand, smoothstep(u_water_h - 0.05, u_water_h + 0.015, v_h));
        vec3 grass = mix(forest_deep, forest_lush, smoothstep(u_water_h, 0.72, v_h + detail));
        col = mix(col, grass, smoothstep(u_water_h - 0.005, u_water_h + 0.035, v_h));
        col = mix(col, rock, smoothstep(0.72, 0.86, v_h + detail));
        col = mix(col, rock, smoothstep(0.34, 0.58, steep) * smoothstep(u_water_h + 0.05, 0.48, v_h));
        float snow_mask = smoothstep(0.82, 0.95, v_h + detail * 0.5) * smoothstep(0.58, 0.88, upness);
        col = mix(col, snow, snow_mask);
    } else if (u_biome == 1) {
        vec3 wet_sand = vec3(0.68, 0.55, 0.35);
        vec3 dune_warm = vec3(0.83, 0.65, 0.39);
        vec3 dune_light = vec3(0.91, 0.79, 0.54);
        vec3 dune_crest = vec3(0.95, 0.85, 0.63);

        float wind_phase = v_world_pos.x * 0.55 + v_world_pos.z * 0.32 + h_broad * 4.5 + h0 * 1.4;
        float ripple = sin(wind_phase) * 0.5 + 0.5;
        float ripple_blend = smoothstep(u_water_h + 0.02, 0.45, v_h) * 0.22;

        vec3 low_to_mid = mix(wet_sand, dune_warm, smoothstep(u_water_h - 0.06, u_water_h + 0.14, v_h));
        vec3 mid_to_high = mix(low_to_mid, dune_light, smoothstep(0.16, 0.56, v_h + (h_broad - 0.5) * 0.12));
        col = mix(mid_to_high, dune_crest, smoothstep(0.50, 0.88, v_h + (h0 - 0.5) * 0.10));
        col = mix(col, dune_crest, ripple * ripple_blend);
    } else {
        vec3 dark_shore = vec3(0.28, 0.29, 0.31);
        vec3 alpine_moss = vec3(0.19, 0.33, 0.18);
        vec3 granite_dark = vec3(0.28, 0.28, 0.30);
        vec3 granite_light = vec3(0.50, 0.49, 0.48);
        vec3 peak_snow = vec3(0.96, 0.98, 1.00);

        vec3 rock_mix = mix(granite_dark, granite_light, h0 * 0.65 + h_broad * 0.35);
        col = mix(dark_shore, alpine_moss, smoothstep(u_water_h, u_water_h + 0.05, v_h) * smoothstep(0.45, 0.15, steep));
        col = mix(col, rock_mix, smoothstep(u_water_h + 0.03, 0.28, v_h));
        float snow_mask = smoothstep(0.66, 0.82, v_h + detail * 0.5) * smoothstep(0.58, 0.88, upness);
        col = mix(col, peak_snow, snow_mask);
    }

    col = clamp(col + detail * 0.6, 0.0, 1.0);

    float bump_strength = (u_biome == 2) ? 0.26 : ((u_biome == 1) ? 0.09 : 0.16);
    vec3 N = normalize(v_normal + vec3(-dhdx * bump_strength, 0.0, -dhdz * bump_strength));
    vec3 L = normalize(u_sun_dir);
    vec3 V = normalize(u_cam_pos - v_world_pos);
    vec3 H = normalize(L + V);

    float diff = max(dot(N, L), 0.0);
    float hemi = mix(0.28, 0.46, upness);
    float spec = pow(max(dot(N, H), 0.0), 32.0) * 0.06;

    vec3 lit = col * (hemi + diff * 0.78) + vec3(1.0, 0.96, 0.88) * spec;

    vec3 final_col = lit;
    if (u_fog_enabled) {
        float dist = length(v_world_pos - u_cam_pos);
        float fog_factor = smoothstep(150.0, 360.0, dist);
        final_col = mix(lit, u_horizon_col, fog_factor);
    }

    fragColor = vec4(final_col, 1.0);
}
"""