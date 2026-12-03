#version 460

// Aneis: o disco e uma esfera achatada. A textura e uma tira em que o eixo x
// corresponde ao raio, por isso a coordenada de textura e calculada a partir
// da distancia ao centro, e nao das coordenadas da esfera.

// definidas em ringSaturn.glsl / ringUranus.glsl (ligado no solar.mlib)
float ringInner();
bool  ringUseAlpha();

uniform sampler2D texUnit;

in vec3 n;
in vec3 ld;
in vec2 localXZ;   // raio exterior = 1
out vec4 colorOut;

void main() {
    float inner = ringInner();
    float r = length(localXZ);
    if (r < inner || r > 1.0) discard;

    float s = (r - inner) / (1.0 - inner);   // 0 no bordo interior, 1 no exterior
    vec4 c = texture(texUnit, vec2(s, 0.5));

    // transparencia: canal alpha (png) ou, se nao houver, o brilho (jpg: as falhas sao escuras)
    float a = ringUseAlpha() ? c.a : smoothstep(0.03, 0.15, max(c.r, max(c.g, c.b)));
    if (a < 0.1) discard;

    // o disco e fino: as duas faces sao iluminadas por igual
    float intensity = abs(dot(normalize(n), normalize(ld)));

    colorOut = vec4(c.rgb * (0.3 + 0.7 * intensity), 1.0);
}
