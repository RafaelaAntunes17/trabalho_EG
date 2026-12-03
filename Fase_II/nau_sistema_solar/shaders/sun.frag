#version 460

// O Sol e a fonte de luz: so a textura, sem iluminacao.

uniform sampler2D texUnit;

in vec2 textCoord;
out vec4 colorOut;

void main() {
    colorOut = vec4(texture(texUnit, textCoord).rgb * 1.2, 1.0);
}
