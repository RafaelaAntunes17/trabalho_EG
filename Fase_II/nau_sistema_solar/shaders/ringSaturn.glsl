#version 460

// Aneis de Saturno: de 1.2 a 1.8 raios do planeta (como no XML original).
// saturnringcolor.jpg nao tem alpha -> transparencia pelo brilho.
// (compilado em separado e ligado ao ring.frag, como o noise.frag na aula 3)

float ringInner()    { return 1.2 / 1.8; }
bool  ringUseAlpha() { return false; }
