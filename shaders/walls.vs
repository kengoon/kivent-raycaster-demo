#ifdef GL_ES
    precision highp float;
#endif
attribute vec2 vPosition;
attribute vec2 vTexCoords0;
uniform mat4 modelview_mat;
uniform mat4 projection_mat;
varying vec2 tex_coord0;
varying vec4 frag_color;   // Not used, but the normal shader of Kivy wants it

void main(void) {
    tex_coord0 = vTexCoords0;
    frag_color = vec4(1.0);
    gl_Position = projection_mat * modelview_mat * vec4(vPosition, 0.0, 1.0);
}
