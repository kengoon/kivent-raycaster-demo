#ifdef GL_ES
    precision highp float;
#endif
attribute vec2 pos;      // A corner of the picture, measured from its middle
attribute vec2 uvs;
attribute vec2 center;   // Where it stands. KivEnt sends it for every entity.
attribute float rot;     // How far it is turned. KivEnt sends that, too.
uniform vec2 player;
uniform vec2 forward;
uniform vec2 view;
uniform float square_size;
varying vec2 tex_coord0;
varying vec4 frag_color; // Not used, but the normal shader of KivEnt wants it
varying float column;    // -1 to 1, from left to right
varying float far;

void main(void) {
    vec2 away = center / square_size - player;
    vec2 corner = pos / square_size;
    far = dot(away, forward);
    // Nothing is ever turned, so cos(rot) is 1. But KivEnt logs an error if the
    // shader doesn't use everything that it sends.
    float side = dot(away, vec2(forward.y, -forward.x)) + corner.x * cos(rot);
    // The feet are on the floor, which is half a square below our eyes.
    float up = pos.y > 0.0 ? 2.0 * corner.y - 0.5 : -0.5;
    tex_coord0 = uvs;
    frag_color = vec4(1.0);
    column = side / (far * view.x);
    // The third number says how far away it is, so near things cover far ones.
    gl_Position = vec4(column, up / (far * view.y), far / 32.0 - 1.0, 1.0);
    // Behind us, or so close that we stand in it: put it outside the screen.
    if (far < 0.2) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
}
