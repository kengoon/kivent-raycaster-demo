uniform sampler2D texture0;
varying vec2 tex_coord0;
varying float column;
varying float far;

void main(void) {
    float kind, across, shade;
    vec4 color = texture2D(texture0, tex_coord0);
    if (color.a < 0.5) discard;
    // The same question as for the walls: how far is the wall in this column?
    if (wall_distance(column, kind, across, shade) < far) discard;
    gl_FragColor = vec4(color.rgb * brightness(far), 1.0);
}
