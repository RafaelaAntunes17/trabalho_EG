#version 330

uniform vec4 diffuse;
uniform vec4 l_color;

in float iv;

out vec4 colorOut;

void main() {
    vec4 base = diffuse;
    float i = iv;
    vec4 cor = max(0.25, i) * base * l_color;
    colorOut = vec4(cor.rgb, base.a);
}
