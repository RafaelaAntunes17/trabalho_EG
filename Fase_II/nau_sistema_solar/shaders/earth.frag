#version 460

// Terra (igual a aula 3, mas com as nuvens da textura em vez de ruido):
//  - dia: textura de cor + especular so nos oceanos (mapa especular)
//  - noite: luzes das cidades
//  - nuvens por cima
//  - transicao suave entre dia e noite junto ao terminador

uniform sampler2D texDay;
uniform sampler2D texSpec;
uniform sampler2D texNight;
uniform sampler2D texClouds;

uniform float shininess = 64.0;

in vec4 eye;
in vec3 n;
in vec3 ld;
in vec2 textCoord;
out vec4 colorOut;

const float AMBIENT = 0.06;

void main() {
    vec4 eColor  = texture(texDay, textCoord);
    vec4 eSpec   = texture(texSpec, textCoord);
    vec4 eNight  = texture(texNight, textCoord);
    float clouds = texture(texClouds, textCoord).r;

    vec3 nd = normalize(n);
    vec3 e  = normalize(vec3(eye));
    vec3 l  = normalize(ld);

    float intensity = max(dot(nd, l), 0.0);

    vec4 spec = vec4(0.0);
    if (intensity > 0.0) {
        vec3 h = normalize(l + e);
        float intSpec = max(dot(h, nd), 0.0);
        // earthSpec.jpg: branco nos oceanos, preto em terra (so o canal .r)
        spec = vec4(eSpec.r) * pow(intSpec, shininess) * 0.6;
    }

    vec4 colorDay   = (intensity * eColor + spec) * (1.0 - clouds) + intensity * clouds;
    vec4 colorNight = eNight * (1.0 - clouds) + eColor * AMBIENT;

    float f = smoothstep(0.0, 0.15, intensity);
    colorOut = vec4(mix(colorNight, colorDay, f).rgb, 1.0);
}
