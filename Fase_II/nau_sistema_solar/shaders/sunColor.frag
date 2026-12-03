#version 460

// Sol sem textura: cor solida.

uniform vec4 diffuse;

out vec4 colorOut;

void main() {
    colorOut = vec4(diffuse.rgb, 1.0);
}
