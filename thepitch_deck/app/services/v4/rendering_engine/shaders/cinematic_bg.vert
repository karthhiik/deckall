// Background Vertex Shader
// WebGL 1.0 / GLSL ES 2.0

attribute vec2 a_position;

void main() {
    gl_Position = vec4(a_position, 0.0, 1.0);
}
