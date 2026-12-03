// The canvas follows the artwork's crop and animates the cloud bands and
// light along the original rings.
const vertexSource = `
attribute vec2 position;
varying vec2 sceneUv;

void main() {
  gl_Position = vec4(position, 0.0, 1.0);
  sceneUv = vec2(position.x + 1.0, 1.0 - position.y) * 0.5;
}
`;

const fragmentSource = `
precision highp float;
varying vec2 sceneUv;
uniform sampler2D scene;
uniform sampler2D atmosphere;
uniform float revolution;
uniform float ringRevolution;

const vec2 imageSize = vec2(1536.0, 1024.0);
const vec2 planetCenter = vec2(1113.0, 526.0);
const vec2 planetRadius = vec2(344.0, 358.0);
const vec3 luminance = vec3(0.2126, 0.7152, 0.0722);
const float pi = 3.14159265359;
const float turn = 2.0 * pi;

vec3 lightAt(vec2 uv) {
  // Smooth the baked cloud detail while keeping the original color and light.
  vec2 stepSize = vec2(48.0) / imageSize;
  vec3 center = texture2D(scene, uv).rgb * 0.20;
  vec3 neighbors =
    texture2D(scene, uv + stepSize * vec2(-0.9, -0.4)).rgb +
    texture2D(scene, uv + stepSize * vec2(0.8, 0.6)).rgb +
    texture2D(scene, uv + stepSize * vec2(-0.4, 0.9)).rgb +
    texture2D(scene, uv + stepSize * vec2(0.5, -0.9)).rgb;
  return center + 0.20 * neighbors;
}

float dustHash(vec2 cell) {
  return fract(sin(dot(cell, vec2(127.1, 311.7))) * 43758.5453);
}

float ringDust(float path, float lane) {
  vec2 grid = vec2(fract(path) * 360.0, lane * 24.0);
  vec2 cell = floor(grid);
  float seed = dustHash(cell);
  vec2 center = vec2(0.31 + 0.38 * seed, 0.25 + 0.5 * dustHash(cell + 6.0));
  vec2 offset = (fract(grid) - center) * vec2(2.7, 4.4);
  return exp(-8.0 * dot(offset, offset)) * smoothstep(0.62, 0.97, seed);
}

vec4 ringLight(vec2 pixel, float radiusSquared, float clearance) {
  // Trace the near and far bands of the artwork so the rings keep their shape.
  float x = pixel.x - 1000.0;
  float nearWidth = mix(77.0, 113.0, smoothstep(780.0, 1500.0, pixel.x));
  float nearBand = (pixel.y - (626.0 - 0.41 * x - 0.00020 * x * x)) / nearWidth;
  float farWidth = mix(42.0, 61.0, smoothstep(1050.0, 1500.0, pixel.x));
  float farBand = (pixel.y - (416.0 - 0.44 * x + 0.00012 * x * x)) / farWidth;

  float nearMask = 1.0 - smoothstep(0.55, 1.1, abs(nearBand));
  nearMask *= mix(1.0 - smoothstep(-13.0, 5.0, clearance), 1.0,
    smoothstep(0.98, 1.07, radiusSquared));
  float farMask = (1.0 - smoothstep(0.63, 1.1, abs(farBand)))
    * smoothstep(1.01, 1.07, radiusSquared);
  float bandMask = max(nearMask, farMask);
  if (bandMask < 0.01) return vec4(0.0);

  bool nearSide = nearMask > farMask;
  float lane = (nearSide ? nearBand : farBand) * 0.5 + 0.5;
  vec2 offset = pixel - planetCenter;
  float major = dot(offset, vec2(0.91, -0.415));
  float angle = acos(clamp(major / mix(840.0, 1130.0, lane), -1.0, 1.0));
  float longitude = (nearSide ? angle : turn - angle) / turn;
  float path = longitude - ringRevolution;
  float ripple = path * turn * 3.0 + lane * 1.1;

  float reflection = pow(max(0.0, cos(ripple)), 5.0);
  float filament = pow(max(0.0, cos(ripple - 0.27)), 31.0);
  float threads = 0.48 + 0.52 * pow(0.5 + 0.5 * cos(lane * 109.0), 3.0);
  float grain = ringDust(path, lane) * (0.48 + 0.52 * reflection);

  vec3 base = texture2D(scene, sceneUv).rgb;
  float tintable = smoothstep(0.032, 0.25, base.r - 0.24 * base.b);
  vec3 hue = mix(vec3(0.96, 0.58, 0.73), vec3(1.0, 0.74, 0.55), lane);
  float visibility = bandMask * tintable;
  float strength = reflection * (0.21 + 0.22 * threads) + 0.17 * filament * threads;
  float alpha = visibility * (0.22 + 0.48 * reflection + 0.28 * grain);
  vec3 lit = min(base * (1.02 + 0.25 * reflection) + hue * (strength + 0.42 * grain), 1.0);
  return vec4(lit * alpha, alpha);
}

void main() {
  vec2 pixel = imageSize * sceneUv;
  vec2 disk = (pixel - planetCenter) / planetRadius;
  float radiusSquared = dot(disk, disk);

  // The front half of the ring crosses in front of the lower hemisphere.
  float ringOffset = pixel.x - 790.0;
  float ringEdge = 630.0 - 0.19 * ringOffset - 0.00040 * ringOffset * ringOffset;
  float clearance = ringEdge - pixel.y;
  vec4 rings = ringLight(pixel, radiusSquared, clearance);
  if (radiusSquared >= 0.97 || clearance <= 10.0) {
    if (rings.a <= 0.0) discard;
    gl_FragColor = rings;
    return;
  }

  float front = sqrt(1.0 - radiusSquared);
  vec2 equator = mat2(0.91, -0.415, 0.415, 0.91) * vec2(disk.x, -disk.y);
  float latitude = asin(clamp(equator.y * 0.98 + front * 0.20, -1.0, 1.0));
  float visibleLongitude = atan(equator.x, front * 0.98 - equator.y * 0.20);
  float longitude = visibleLongitude / turn + revolution + 0.21;

  // Overlap the atlas ends without reversing the direction of the texture.
  float phase = fract(longitude);
  float atlasX = 0.14 + 0.86 * phase;
  float atlasY = 0.5 - latitude / pi;
  vec3 clouds = texture2D(atmosphere, vec2(atlasX, atlasY)).rgb;
  if (phase > 0.84) {
    vec3 wrap = texture2D(atmosphere, vec2(atlasX - 0.86, atlasY)).rgb;
    clouds = mix(clouds, wrap, smoothstep(0.84, 1.0, phase));
  }
  float cloudTone = dot(clouds, luminance);
  vec3 bakedLight = lightAt(sceneUv);
  float lightLevel = smoothstep(0.018, 0.26, dot(bakedLight, luminance));
  float cloudContrast = smoothstep(0.19, 0.61, cloudTone);
  vec3 cloudColor = mix(vec3(0.055, 0.016, 0.088), vec3(0.58, 0.255, 0.67), cloudContrast);
  vec3 litCloud = cloudColor * (0.12 + 0.92 * lightLevel);
  vec3 color = mix(bakedLight, litCloud, 0.83);

  float rimMask = 1.0 - smoothstep(0.72, 0.97, radiusSquared);
  float ringMask = smoothstep(10.0, 62.0, clearance);
  float alpha = rimMask * ringMask * 0.97;
  vec4 globe = vec4(clamp(color, 0.0, 1.0) * alpha, alpha);
  gl_FragColor = rings + globe * (1.0 - rings.a);
}
`;

function compileShader(gl, type, source) {
  const shader = gl.createShader(type);
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    throw new Error(gl.getShaderInfoLog(shader));
  }
  return shader;
}

async function loadTexture(gl, url, unit) {
  const image = new Image();
  image.src = url;
  await image.decode();

  const texture = gl.createTexture();
  gl.activeTexture(gl.TEXTURE0 + unit);
  gl.bindTexture(gl.TEXTURE_2D, texture);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
}

export async function createPlanetRenderer(canvas) {
  const gl = canvas.getContext("webgl", { antialias: false, depth: false, powerPreference: "low-power" });
  if (!gl) return null;

  const vertex = compileShader(gl, gl.VERTEX_SHADER, vertexSource);
  const fragment = compileShader(gl, gl.FRAGMENT_SHADER, fragmentSource);
  const program = gl.createProgram();
  gl.attachShader(program, vertex);
  gl.attachShader(program, fragment);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    throw new Error(gl.getProgramInfoLog(program));
  }
  gl.deleteShader(vertex);
  gl.deleteShader(fragment);

  await Promise.all([
    loadTexture(gl, "assets/orbit.webp", 0),
    loadTexture(gl, "assets/planet-clouds.webp", 1),
  ]);

  gl.useProgram(program);
  const quad = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, quad);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const position = gl.getAttribLocation(program, "position");
  gl.enableVertexAttribArray(position);
  gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
  gl.uniform1i(gl.getUniformLocation(program, "scene"), 0);
  gl.uniform1i(gl.getUniformLocation(program, "atmosphere"), 1);
  const revolution = gl.getUniformLocation(program, "revolution");
  const ringRevolution = gl.getUniformLocation(program, "ringRevolution");
  gl.viewport(0, 0, canvas.width, canvas.height);

  canvas.addEventListener("webglcontextlost", () => { canvas.hidden = true; });

  const rotationMs = 24_000;
  const ringLightingMs = 14_000;
  return elapsed => {
    if (gl.isContextLost()) return;
    gl.uniform1f(revolution, (elapsed % rotationMs) / rotationMs);
    gl.uniform1f(ringRevolution, (elapsed % ringLightingMs) / ringLightingMs);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    canvas.hidden = false;
  };
}
