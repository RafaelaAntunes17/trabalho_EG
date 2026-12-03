#version 460

// Vertex shader comum a todos os corpos (estilo da aula 3).
// A diferenca para a aula 3: a luz nao e direcional. O Sol esta na origem
// do mundo, por isso a direcao da luz e calculada para cada vertice.

uniform mat4 m_pvm;
uniform mat4 m_viewModel;
uniform mat4 m_view;
uniform mat3 m_normal;

in vec4 position;   // espaco local
in vec3 normal;     // espaco local
in vec2 texCoord0;

out vec4 eye;       // vetor para o olho      (espaco camara)
out vec3 n;         // normal                 (espaco camara)
out vec3 ld;        // vetor para o Sol       (espaco camara)
out vec2 textCoord;
out vec2 localXZ;   // posicao local no plano XZ (usada pelos aneis)

void main() {
    vec4 p   = m_viewModel * position;
    vec4 sun = m_view * vec4(0.0, 0.0, 0.0, 1.0);

    textCoord = texCoord0;
    localXZ   = position.xz;
    n   = normalize(m_normal * normal);
    eye = -p;
    ld  = vec3(sun - p);

    gl_Position = m_pvm * position;
}
