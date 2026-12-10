#version 330

uniform vec4 l_color;
uniform sampler2D texDay;
uniform sampler2D texSpecular;
uniform sampler2D texNight;
uniform sampler2D texClouds;
uniform float shininess;

in vec4 eye;
in vec3 n;
in vec3 ld;
in vec2 tc;

out vec4 colorOut;

void main() {
    vec4 base = texture(texDay, tc);
    float c = texture(texClouds, tc).r;
    vec3 nn = normalize(n);
    vec3 l = normalize(ld);
    float i = max(dot(nn, l), 0.0);
    vec4 cor = max(0.25, i) * base * l_color;
    if (i > 0.0) {
        vec3 h = normalize(l + normalize(vec3(eye)));
        cor += vec4(pow(max(dot(h, nn), 0.0), shininess)) * texture(texSpecular, tc).r;
    }
    cor = cor * (1.0 - c) + max(0.25, i) * c;
    vec4 noite = texture(texNight, tc) * (1.0 - c);
    cor = mix(noite, cor, smoothstep(0.0, 0.1, i));
    colorOut = vec4(cor.rgb, base.a);
}
