HORIZON_COLOR = (0.76, 0.86, 0.94)
ZENITH_COLOR = (0.34, 0.58, 0.85)

SKY_VS = """
#version 330
in vec3 in_pos;
uniform mat4 u_proj;
uniform mat4 u_view;
out vec3 v_dir;
void main() {
    v_dir = normalize(in_pos);
    gl_Position = u_proj * u_view * vec4(in_pos, 1.0);
}
"""

SKY_FS = """
#version 330
in vec3 v_dir;
uniform vec3 u_sun_dir;
uniform vec3 u_horizon_col;
uniform vec3 u_zenith_col;
out vec4 fragColor;

void main() {
    vec3 dir = normalize(v_dir);
    float h = clamp(dir.y, 0.0, 1.0);
    vec3 sky = mix(u_horizon_col, u_zenith_col, pow(h, 0.65));

    vec3 sun = normalize(u_sun_dir);
    float sun_cos = max(dot(dir, sun), 0.0);
    float halo = pow(sun_cos, 10.0) * 0.22 + pow(sun_cos, 64.0) * 0.25;
    sky += vec3(1.0, 0.94, 0.80) * halo;

    fragColor = vec4(sky, 1.0);
}
"""