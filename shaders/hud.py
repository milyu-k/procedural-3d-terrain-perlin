HUD_VS = """
#version 330
in vec2 in_pos;
in vec2 in_uv;
uniform vec2 u_offset;
uniform vec2 u_size;
out vec2 v_uv;
void main() {
    v_uv = in_uv;
    vec2 ndc = u_offset + in_pos * u_size;
    gl_Position = vec4(ndc, 0.0, 1.0);
}
"""

HUD_FS = """
#version 330
in vec2 v_uv;
uniform sampler2D u_tex;
out vec4 fragColor;
void main() {
    fragColor = texture(u_tex, v_uv);
}
"""