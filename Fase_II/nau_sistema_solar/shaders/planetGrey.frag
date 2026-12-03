#version 460

// Igual ao planet.frag, para texturas em tons de cinzento (1 canal, ex: moonmap1k.jpg).
// O Nau carrega-as com um so canal (vermelho), por isso usa-se .r nos tres canais,
// tal como o earthSpec.jpg na aula 3.

uniform sampler2D texUnit;

in vec3 n;
in vec3 ld;
in vec2 textCoord;
out vec4 colorOut;

const float AMBIENT = 0.06;

void main() {
    vec3 color = vec3(texture(texUnit, textCoord).r);

    float intensity = max(dot(normalize(n), normalize(ld)), 0.0);

    colorOut = vec4(color * max(intensity, AMBIENT), 1.0);
}
