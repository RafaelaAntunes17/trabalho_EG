"""Escreve o fragment shader de cada material, conforme o lighting e as camadas.

Baseado nos shaders das aulas de VTR: simple e v4 (aula 2), texture e noise (aula 3).
"""

import re

AMBIENTE = 0.25
SHININESS = 64.0
LEVELS = 4.0

UNIFORM = {"day": "texDay", "specular": "texSpecular", "night": "texNight", "clouds": "texClouds"}

RUIDO = """
float snoise(vec4);

float perlinNoise(vec4 p) {
    float c = 0.0, amp = 1.0, freq = 1.0;
    for (int i = 0; i < 5; ++i) {
        c += snoise(p * freq) * amp;
        amp *= 0.5;
        freq *= 2.0;
    }
    return c * 0.5 + 0.5;
}
"""


def g(v):
    """Um número em GLSL, com ponto decimal."""
    s = f"{v:.6f}".rstrip("0")
    return s + "0" if s.endswith(".") else s


def corpo(modo, camadas):
    """As instruções do main."""
    c = {papel: (textura, velocidade) for papel, textura, velocidade in camadas}
    L = ["vec4 base = texture(texDay, tc);" if "day" in c else "vec4 base = diffuse;"]
    if "clouds" in c:
        textura, velocidade = c["clouds"]
        if textura:
            L.append("float c = texture(texClouds, tc).r;")
        else:
            L.append(f"float c = smoothstep(0.4, 0.9, perlinNoise(vec4(tc * 32.0, time * {g(velocidade)}, 0.0)));")

    if modo == "none":
        L.append("vec4 cor = mix(base, vec4(1.0), c);" if "clouds" in c else "vec4 cor = base;")
        return L + ["colorOut = vec4(cor.rgb, base.a);"]

    if modo == "per_vertex":
        L.append("float i = iv;")
    else:
        L += ["vec3 nn = normalize(n);",
              "vec3 l = normalize(ld);",
              "float i = max(dot(nn, l), 0.0);"]
    if modo == "toon":
        L.append("i = ceil(i * levels) / levels;")
    L.append(f"vec4 cor = max({AMBIENTE}, i) * base * l_color;")
    if modo == "phong":
        brilho = "vec4(pow(max(dot(h, nn), 0.0), shininess))"
        if "specular" in c:
            brilho += " * texture(texSpecular, tc).r"
        L += ["if (i > 0.0) {",
              "    vec3 h = normalize(l + normalize(vec3(eye)));",
              f"    cor += {brilho};",
              "}"]
    if "clouds" in c:
        L.append(f"cor = cor * (1.0 - c) + max({AMBIENTE}, i) * c;")
    if "night" in c:
        L += ["vec4 noite = texture(texNight, tc)" + (" * (1.0 - c);" if "clouds" in c else ";"),
              "cor = mix(noite, cor, smoothstep(0.0, 0.1, i));"]
    return L + ["colorOut = vec4(cor.rgb, base.a);"]


def fragmento(modo, camadas, shininess=None, levels=None):
    """O fragment shader. Sem shininess, o valor vem do .mlib."""
    main = "\n".join("    " + linha for linha in corpo(modo, camadas))
    uniforms = [("vec4", "diffuse"), ("vec4", "l_color"), ("float", "time")]
    uniforms += [("sampler2D", UNIFORM[papel]) for papel, textura, _ in camadas if textura]
    constantes = [("levels", levels or LEVELS)]
    if shininess is None:
        uniforms.append(("float", "shininess"))
    else:
        constantes.append(("shininess", shininess))
    entradas = [("vec4", "eye"), ("vec3", "n"), ("vec3", "ld"), ("vec2", "tc"), ("float", "iv")]

    def usado(nome):
        return re.search(rf"\b{nome}\b", main)

    L = ["#version 330", ""]
    L += [f"uniform {tipo} {nome};" for tipo, nome in uniforms if usado(nome)]
    L += [f"const float {nome} = {g(valor)};" for nome, valor in constantes if usado(nome)]
    L += [""] + [f"in {tipo} {nome};" for tipo, nome in entradas if usado(nome)]
    L += ["", "out vec4 colorOut;"]
    if usado("perlinNoise"):
        L.append(RUIDO.rstrip())
    return "\n".join(L) + "\n\nvoid main() {\n" + main + "\n}\n"
