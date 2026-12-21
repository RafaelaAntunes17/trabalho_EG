"""Matrizes 4x4 para as transformações dos objetos."""

import numpy as np


def mul(a, b):
    return a @ b


def translacao(v):
    m = np.eye(4)
    m[:3, 3] = v
    return m


def escala(v):
    return np.diag([*v, 1.0])


def rotacao(graus, eixo):
    """Rotação à volta de um eixo (fórmula de Rodrigues)."""
    m = np.eye(4)
    norma = np.linalg.norm(eixo)
    if norma == 0:
        return m
    x, y, z = np.array(eixo) / norma
    a = np.radians(graus)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    m[:3, :3] += np.sin(a) * k + (1 - np.cos(a)) * (k @ k)
    return m


def eixo_angulo(r):
    """Matriz de rotação 3x3 -> (x, y, z, graus)."""
    v = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]])
    graus = np.degrees(np.arctan2(np.linalg.norm(v), np.trace(r) - 1))
    if graus < 1e-6:
        return 0.0, 1.0, 0.0, 0.0
    if graus > 179.999:                 # meia volta: v é quase zero
        colunas = r + np.eye(3)
        v = colunas[:, np.argmax(np.linalg.norm(colunas, axis=0))]
    eixo = v / np.linalg.norm(v)
    if max(eixo, key=abs) < 0:          # o mesmo eixo, mas com o sinal positivo
        eixo, graus = -eixo, 360 - graus
    return *eixo, graus


def decompor(m):
    """M = T * R * S -> (translação, rotação, escala, aviso)."""
    t = m[:3, 3]
    s = np.linalg.norm(m[:3, :3], axis=0)
    if s.min() < 1e-12:
        return t, (0.0, 1.0, 0.0, 0.0), s, "tem escala zero num eixo"
    r = m[:3, :3] / s
    if np.linalg.det(r) < 0:
        s[0], r[:, 0] = -s[0], -r[:, 0]
    aviso = None
    if not np.allclose(r.T @ r, np.eye(3), atol=1e-4):
        aviso = "fica deformado: o Nau mostra uma aproximação"
        u, _, vt = np.linalg.svd(r)     # a rotação mais próxima
        r = u @ vt
    return t, eixo_angulo(r), s, aviso
