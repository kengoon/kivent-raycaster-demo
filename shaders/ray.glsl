#ifdef GL_ES
    precision highp float;
#endif

uniform sampler2D map;      // One dot for each square, see Building.draw
uniform float map_size;     // Squares in a row
uniform vec2 player;        // Where the player is, in squares
uniform vec2 forward;       // Where the player looks, with length 1
uniform vec2 view;          // How much we see to the side and up, in squares, one square away
uniform float light;        // 1 is normal, and more when a shot lights up the room

// Where one column of the screen looks. x is from -1 (left) to 1 (right).
vec2 ray_of(float x) {
    return forward + vec2(forward.y, -forward.x) * x * view.x;
}

// Things far away are darker.
float brightness(float far) {
    return (0.75 + 0.25 * light) / (1.0 + far * far * 0.025 / light);
}

// Walk from square to square until there is a wall. Returns how far it is,
// measured straight ahead, so walls look straight and not round.
float wall_distance(float x, out float kind, out float across, out float shade) {
    vec2 ray = ray_of(x);
    ray += (1.0 - step(0.00001, abs(ray))) * 0.00001;   // never divide by 0
    vec2 square = floor(player);
    vec2 way = sign(ray);
    vec2 step_size = abs(1.0 / ray);
    vec2 next = (way * (square - player + 0.5) + 0.5) * step_size;
    float far = 0.0;
    bool sideways = false;
    kind = 0.0;
    for (int i = 0; i < 64; i++) {
        sideways = next.x < next.y;
        if (sideways) {
            far = next.x; next.x += step_size.x; square.x += way.x;
        } else {
            far = next.y; next.y += step_size.y; square.y += way.y;
        }
        vec4 found = texture2D(map, (square + 0.5) / map_size);
        kind = floor(found.r * 255.0 + 0.5);
        if (kind > 0.5) {
            if (found.b < 0.25) break;
            // A door is a thin wall in the middle of its square. It slides to
            // the side, so there is a gap from 0 to found.g.
            bool door_sideways = found.b < 0.75;
            vec2 middle = (square + 0.5 - player) / ray;
            float door_far = door_sideways ? middle.x : middle.y;
            vec2 place = player + ray * door_far - square;
            float along = door_sideways ? place.y : place.x;
            if (along >= found.g && along >= 0.0 && along < 1.0) {
                across = along - found.g;
                shade = door_sideways ? 0.7 : 1.0;
                return door_far;
            }
            kind = 0.0;   // We look through the gap, or past the door
        }
    }
    vec2 hit = player + ray * far;
    across = sideways ? fract(-way.x * hit.y) : fract(way.y * hit.x);
    shade = sideways ? 0.7 : 1.0;
    return far;
}
