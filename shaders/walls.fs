uniform sampler2D texture0;   // All pictures, next to each other
uniform float pictures;       // How many there are
uniform float floor_picture;  // Which one is for the floor, and for the ceiling?
uniform float ceiling_picture;
varying vec2 tex_coord0;

vec3 picture(float number, vec2 place) {
    // Not the outer edge, or we would see a bit of the next picture
    float x = (number + clamp(place.x, 0.004, 0.996)) / pictures;
    return texture2D(texture0, vec2(x, clamp(place.y, 0.004, 0.996))).rgb;
}

void main(void) {
    // -1 to 1, from left to right and from bottom to top
    vec2 screen = tex_coord0 * 2.0 - 1.0;
    float kind, across, shade;
    float far = wall_distance(screen.x, kind, across, shade);
    float height = 0.5 / (far * view.y);   // Half of the wall on the screen
    vec3 color;
    if (abs(screen.y) < height) {
        color = picture(kind - 1.0, vec2(across, 0.5 - 0.5 * screen.y / height)) * shade;
    } else {
        // How far away is this dot of the floor? And which place is it?
        far = 0.5 / (abs(screen.y) * view.y);
        vec2 place = fract(player + ray_of(screen.x) * far);
        color = picture(screen.y > 0.0 ? ceiling_picture : floor_picture, place) * 0.8;
    }
    gl_FragColor = vec4(color * brightness(far), 1.0);
}
