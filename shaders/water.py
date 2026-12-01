WATER_VS = """
#version 330
in vec3 in_pos;
uniform mat4 u_proj;
uniform mat4 u_view;
out vec3 v_world_pos;
void main() {
    v_world_pos = in_pos;
    gl_Position = u_proj * u_view * vec4(in_pos, 1.0);
}
"""

WATER_FS = """
#version 330
in vec3 v_world_pos;
uniform vec3 u_sun_dir;
uniform vec3 u_cam_pos;
uniform float u_time;
uniform int u_biome;
uniform float u_island_radius;
uniform bool u_fog_enabled;
uniform vec3 u_horizon_col;
out vec4 fragColor;

float wave_height(vec2 p, float t) {
    float h = 0.0;
    h += sin(dot(p, vec2(0.24, 0.14)) + t * 1.25) * 0.36;
    h += sin(dot(p, vec2(-0.18, 0.27)) - t * 1.05 + 1.3) * 0.28;
    h += sin(dot(p, vec2(0.42, -0.36)) + t * 1.65 + 2.6) * 0.20;
    h += cos(dot(p, vec2(-0.55, -0.48)) - t * 1.95 + 0.7) * 0.16;
    return h;
}

void main() {
    vec2 p = v_world_pos.xz;
    float eps = 0.25;
    float h0 = wave_height(p, u_time);
    float hx = wave_height(p + vec2(eps, 0.0), u_time);
    float hz = wave_height(p + vec2(0.0, eps), u_time);

    float radial_dist = length(p);
    float shore_zone = 1.0 - smoothstep(u_island_radius * 0.45, u_island_radius * 1.05, radial_dist);
    float ripple_detail = sin(radial_dist * 1.35 - u_time * 2.2 + h0 * 2.0) * 0.03 * shore_zone;

    float dwdx = (hx - h0) / eps + ripple_detail;
    float dwdz = (hz - h0) / eps - ripple_detail;

    vec3 N = normalize(vec3(-dwdx * 0.08, 1.0, -dwdz * 0.08));
    vec3 L = normalize(u_sun_dir);
    vec3 V = normalize(u_cam_pos - v_world_pos);
    vec3 H = normalize(L + V);

    float diff = max(dot(N, L), 0.0);
    float fresnel = pow(1.0 - max(dot(N, V), 0.0), 3.6);
    float soft_spec = pow(max(dot(N, H), 0.0), 36.0) * 0.28 + pow(max(dot(N, H), 0.0), 96.0) * 0.22;

    vec3 deep_col = (u_biome == 1) ? vec3(0.07, 0.36, 0.48) : vec3(0.05, 0.25, 0.45);
    vec3 shallow_tint = (u_biome == 1) ? vec3(0.20, 0.54, 0.62) : vec3(0.14, 0.42, 0.58);
    vec3 base_water = mix(deep_col, shallow_tint, shore_zone * 0.45);

    vec3 sky_refl = u_horizon_col * 0.95;
    vec3 water_col = mix(base_water, sky_refl, clamp(fresnel * 0.62, 0.0, 0.72)) * (0.62 + diff * 0.55);
    water_col += vec3(1.0, 0.97, 0.90) * soft_spec;

    float shore_shimmer = smoothstep(0.55, 0.95, h0 * 0.5 + 0.5) * shore_zone * 0.14;
    water_col = mix(water_col, vec3(0.90, 0.95, 0.98), shore_shimmer);

    vec3 final_col = water_col;
    if (u_fog_enabled) {
        float dist = length(v_world_pos - u_cam_pos);
        float fog_factor = smoothstep(150.0, 360.0, dist);
        final_col = mix(water_col, u_horizon_col, fog_factor);
    }

    float fade_out = 1.0 - smoothstep(u_island_radius * 0.85, u_island_radius * 2.35, radial_dist);
    float alpha = 0.80 * fade_out;

    fragColor = vec4(final_col, alpha);
}
"""