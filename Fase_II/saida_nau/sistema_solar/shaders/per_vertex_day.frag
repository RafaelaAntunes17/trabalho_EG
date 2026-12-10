#version 330

uniform vec4 l_color;
uniform sampler2D texDay;

in vec2 tc;
in float iv;

out vec4 colorOut;

void main() {
    vec4 base = texture(texDay, tc);
    float i = iv;
    vec4 cor = max(0.25, i) * base * l_color;
    colorOut = vec4(cor.rgb, base.a);
}
