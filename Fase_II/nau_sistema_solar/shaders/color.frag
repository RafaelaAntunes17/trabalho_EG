#version 460

// Corpo sem textura: cor solida com iluminacao difusa do Sol.

uniform vec4 diffuse;

in vec3 n;
in vec3 ld;
out vec4 colorOut;

const float AMBIENT = 0.06;

void main() {
    float intensity = max(dot(normalize(n), normalize(ld)), 0.0);
    colorOut = vec4(diffuse.rgb * max(intensity, AMBIENT), 1.0);
}
