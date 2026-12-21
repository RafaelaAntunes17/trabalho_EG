#version 330

// Gerado pela Caravela (transformacao.py): vertex shader comum a todos os materiais.

uniform mat4 m_pvm;
uniform mat4 m_viewModel;
uniform mat4 m_view;
uniform mat3 m_normal;
uniform vec4 l_dir;        // direção da luz (espaço global)

in vec4 position;          // espaço local
in vec3 normal;            // espaço local
in vec4 texCoord0;

out vec4 eye;              // vetor para o olho      (espaço câmara)
out vec3 n;                // normal                 (espaço câmara)
out vec3 ld;               // vetor para a luz       (espaço câmara)
out vec2 tc;               // coordenadas de textura
out float iv;              // intensidade calculada no vértice (lighting per_vertex)

void main() {
    n   = normalize(m_normal * normal);
    eye = -(m_viewModel * position);
    ld  = normalize(vec3(m_view * -l_dir));
    tc  = texCoord0.st;
    iv  = max(dot(n, ld), 0.0);

    gl_Position = m_pvm * position;
}
