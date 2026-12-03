#version 460

// Planetas e luas: textura de cor + iluminacao difusa do Sol (aulas 2 e 3).
// O lado oposto ao Sol fica com uma luz ambiente fraca.

uniform sampler2D texUnit;

in vec3 n;
in vec3 ld;
in vec2 textCoord;
out vec4 colorOut;

const float AMBIENT = 0.06;

void main() {
    vec4 color = texture(texUnit, textCoord);

    vec3 nd = normalize(n);
    vec3 l  = normalize(ld);
    float intensity = max(dot(nd, l), 0.0);

    colorOut = vec4(color.rgb * max(intensity, AMBIENT), 1.0);
}
