#version 330

uniform sampler2D texDay;

in vec2 tc;

out vec4 colorOut;

void main() {
    vec4 base = texture(texDay, tc);
    vec4 cor = base;
    colorOut = vec4(cor.rgb, base.a);
}
