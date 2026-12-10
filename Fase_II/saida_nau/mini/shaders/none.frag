#version 330

uniform vec4 diffuse;


out vec4 colorOut;

void main() {
    vec4 base = diffuse;
    vec4 cor = base;
    colorOut = vec4(cor.rgb, base.a);
}
