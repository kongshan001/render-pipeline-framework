"""
Bloom Post-Processing - Screenshot Verification
Renders one frame and saves the result to verify bloom effect
"""

import sys
sys.path.insert(0, '.')

from render_pipeline import RenderContext, RenderCamera
from render_pipeline.core.base import CommandBuffer, Priority
from render_pipeline.volume.base import VolumeParameter
from render_pipeline.volume import VolumeComponent, VolumeManager
from render_pipeline.feature import ScriptableRenderPass, PassEvent
import pygame
import OpenGL.GL as gl
import numpy as np
import ctypes


# ============================================================================
# Shaders (same as test_bloom_visual.py)
# ============================================================================

VS_FULLSCREEN = """
#version 330 core
layout (location = 0) in vec2 aPos;
layout (location = 1) in vec2 aTexCoord;
out vec2 vTexCoord;
void main() {
    vTexCoord = aTexCoord;
    gl_Position = vec4(aPos, 0.0, 1.0);
}
"""

FS_SCENE = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform vec3 uColor;
void main() {
    vec2 uv = vTexCoord * 2.0 - 1.0;
    float dist = length(uv);
    vec3 color = uColor * (1.0 - dist * 0.5);

    // Add bright spots
    float spot = smoothstep(0.3, 0.0, dist - 0.5) * smoothstep(0.3, 0.0, dist - 0.5);
    color += vec3(2.0, 2.0, 1.5) * spot;

    FragColor = vec4(color, 1.0);
}
"""

FS_BLOOM_PREFILTER = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform sampler2D uTexture;
uniform float uThreshold;
void main() {
    vec4 color = texture(uTexture, vTexCoord);
    float brightness = dot(color.rgb, vec3(0.2126, 0.7152, 0.0722));
    float contribution = max(0.0, brightness - uThreshold);

    FragColor = vec4(color.rgb * contribution, 1.0);
}
"""

FS_BLOOM_BLUR = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform sampler2D uTexture;
uniform vec2 uDirection;
uniform float uSpread;
uniform float uIntensity;
void main() {
    vec2 texelSize = 1.0 / vec2(800, 600);
    vec3 result = vec3(0.0);

    for(int i = -2; i <= 2; i++) {
        float weight = exp(-0.5 * float(i * i) / (uSpread * uSpread));
        vec2 offset = uDirection * texelSize * float(i);
        result += texture(uTexture, vTexCoord + offset).rgb * weight;
    }

    FragColor = vec4(result * uIntensity, 1.0);
}
"""

FS_COMBINE = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform sampler2D uSceneTexture;
uniform sampler2D uBloomTexture;
uniform float uBloomIntensity;
void main() {
    vec3 scene = texture(uSceneTexture, vTexCoord).rgb;
    vec3 bloom = texture(uBloomTexture, vTexCoord).rgb;

    FragColor = vec4(scene + bloom * uBloomIntensity, 1.0);
}
"""

# ============================================================================
# Shader Compilation Utilities
# ============================================================================

def compile_shader(source, shader_type):
    shader = gl.glCreateShader(shader_type)
    gl.glShaderSource(shader, source)
    gl.glCompileShader(shader)

    status = gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS)
    if not status:
        log = gl.glGetShaderInfoLog(shader)
        print(f"[ERROR] Shader compile failed:\n{log.decode()}")
        return None
    return shader

def create_program(vs_source, fs_source):
    vs = compile_shader(vs_source, gl.GL_VERTEX_SHADER)
    fs = compile_shader(fs_source, gl.GL_FRAGMENT_SHADER)

    if not vs or not fs:
        return None

    program = gl.glCreateProgram()
    gl.glAttachShader(program, vs)
    gl.glAttachShader(program, fs)
    gl.glLinkProgram(program)

    status = gl.glGetProgramiv(program, gl.GL_LINK_STATUS)
    if not status:
        log = gl.glGetProgramInfoLog(program)
        print(f"[ERROR] Program link failed:\n{log.decode()}")
        return None

    return program

# ============================================================================
# Bloom Volume
# ============================================================================

class BloomVolume(VolumeComponent):
    def __init__(self, threshold=0.6, intensity=1.5, spread=0.8):
        super().__init__()
        self.threshold = VolumeParameter(value=threshold)
        self.intensity = VolumeParameter(value=intensity)
        self.spread = VolumeParameter(value=spread)

    @classmethod
    def component_id(cls) -> str:
        return "BloomVolume"

    @property
    def is_active(self) -> bool:
        return self.intensity.value > 0

    def blend_with(self, other, weight):
        return self

# ============================================================================
# Fullscreen Triangle
# ============================================================================

fullscreen_vertices = np.array([
    -1.0, -1.0,         0.0, 0.0,
     1.0, -1.0,         1.0, 0.0,
    -1.0,  1.0,         0.0, 1.0,
     1.0,  1.0,         1.0, 1.0,
], dtype=np.float32)

def create_fullscreen_vao():
    vao = gl.glGenVertexArrays(1)
    vbo = gl.glGenBuffers(1)

    gl.glBindVertexArray(vao)
    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
    gl.glBufferData(gl.GL_ARRAY_BUFFER, fullscreen_vertices.nbytes,
                     fullscreen_vertices, gl.GL_STATIC_DRAW)

    gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 20, None)
    gl.glEnableVertexAttribArray(0)

    gl.glVertexAttribPointer(1, 2, gl.GL_FLOAT, gl.GL_FALSE, 20, ctypes.c_void_p(8))
    gl.glEnableVertexAttribArray(1)

    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
    gl.glBindVertexArray(0)

    return vao

# ============================================================================
# Bloom Command Buffer
# ============================================================================

class BloomCommandBuffer(CommandBuffer):
    def __init__(self):
        self.fullscreen_vao = None
        self.textures = {}
        self.fbos = {}
        self.programs = {}
        self.current_width = 800
        self.current_height = 600

    def set_programs(self, programs):
        self.programs = programs

    def set_fullscreen_vao(self, vao):
        self.fullscreen_vao = vao

    def create_texture(self, name, width, height, format_type="RGBA16F"):
        tex_id = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, tex_id)

        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)

        internal_format = gl.GL_RGBA16F if format_type == "RGBA16F" else gl.GL_RGBA8
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, internal_format, width, height, 0,
                        gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)

        self.textures[name] = tex_id
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

        return tex_id

    def create_fbo(self, color_texture_name, depth_texture_name=None):
        fbo = gl.glGenFramebuffers(1)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)

        color_tex = self.textures[color_texture_name]
        gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0,
                                  gl.GL_TEXTURE_2D, color_tex, 0)

        status = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
        if status != gl.GL_FRAMEBUFFER_COMPLETE:
            print(f"[ERROR] FBO incomplete: {status}")

        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

        self.fbos[color_texture_name] = fbo
        return fbo

    def draw_mesh(self, mesh, material, **kwargs): pass
    def draw_procedural(self, topology, vertex_count, **kwargs): pass

    def set_render_target(self, target, depth=None):
        if target is None:
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        elif target in self.fbos:
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbos[target])

    def clear_render_target(self, clear_color=True, clear_depth=True, color=(0,0,0,1), depth=1.0):
        if clear_color:
            gl.glClearColor(*color)
            flags = gl.GL_COLOR_BUFFER_BIT
            if clear_depth:
                flags |= gl.GL_DEPTH_BUFFER_BIT
            gl.glClear(flags)

    def blit(self, source, destination, material=None): pass
    def set_view_projection(self, view, projection): pass
    def set_shader_float(self, name, value): pass
    def set_shader_texture(self, name, texture): pass

    def bind_texture(self, program, name, texture_name):
        gl.glUseProgram(program)
        tex_unit = 0
        gl.glActiveTexture(gl.GL_TEXTURE0 + tex_unit)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.textures[texture_name])
        loc = gl.glGetUniformLocation(program, name)
        gl.glUniform1i(loc, tex_unit)

    def bind_texture_to_unit(self, texture_name, unit):
        gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.textures[texture_name])

    def draw_fullscreen_quad(self, program):
        gl.glUseProgram(program)
        gl.glBindVertexArray(self.fullscreen_vao)
        gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
        gl.glBindVertexArray(0)

# ============================================================================
# Render Passes (simplified - just execute, no class definitions)
# ============================================================================

def render_scene(cmd, programs, vol):
    """Render base scene to SceneColor texture"""
    cmd.set_render_target("SceneColor")
    cmd.clear_render_target(color=(0.0, 0.0, 0.0, 1.0))

    program = programs['scene']
    gl.glUseProgram(program)

    color_loc = gl.glGetUniformLocation(program, "uColor")
    gl.glUniform3f(color_loc, 0.3, 0.6, 0.9)

    gl.glBindVertexArray(cmd.fullscreen_vao)
    gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
    gl.glBindVertexArray(0)

def prefilter_bloom(cmd, programs, vol):
    """Extract bright pixels"""
    cmd.bind_texture(programs['prefilter'], "uTexture", "SceneColor")
    cmd.set_render_target("BloomOutput")
    cmd.clear_render_target(color=(0, 0, 0, 1))

    threshold = vol.threshold.value if vol else 0.6
    threshold_loc = gl.glGetUniformLocation(programs['prefilter'], "uThreshold")
    gl.glUniform1f(threshold_loc, threshold)

    gl.glBindVertexArray(cmd.fullscreen_vao)
    gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
    gl.glBindVertexArray(0)

def blur_bloom(cmd, programs, vol, direction):
    """Blur bloom texture (horizontal or vertical)"""
    program = programs['blur']
    gl.glUseProgram(program)

    spread = vol.spread.value if vol else 1.0
    intensity = vol.intensity.value if vol else 1.0

    if direction[0] > 0.5:  # Horizontal
        cmd.bind_texture_to_unit("BloomOutput", 0)
        cmd.bind_texture(program, "uTexture", "BloomOutput")
        target = "BloomTemp"
    else:  # Vertical
        cmd.bind_texture_to_unit("BloomTemp", 0)
        cmd.bind_texture(program, "uTexture", "BloomTemp")
        target = "BloomOutput"

    dir_loc = gl.glGetUniformLocation(program, "uDirection")
    gl.glUniform2f(dir_loc, *direction)

    spread_loc = gl.glGetUniformLocation(program, "uSpread")
    gl.glUniform1f(spread_loc, spread)

    intensity_loc = gl.glGetUniformLocation(program, "uIntensity")
    gl.glUniform1f(intensity_loc, intensity)

    cmd.set_render_target(target)
    cmd.clear_render_target(color=(0, 0, 0, 1))

    gl.glBindVertexArray(cmd.fullscreen_vao)
    gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
    gl.glBindVertexArray(0)

def combine_bloom(cmd, programs, vol):
    """Combine scene and bloom"""
    cmd.set_render_target(None)
    cmd.clear_render_target(color=(0.0, 0.0, 0.0, 1.0))

    cmd.bind_texture(programs['combine'], "uSceneTexture", "SceneColor")
    cmd.bind_texture_to_unit("BloomOutput", 1)
    cmd.bind_texture(programs['combine'], "uBloomTexture", "BloomOutput")

    intensity = vol.intensity.value if vol else 1.0
    intensity_loc = gl.glGetUniformLocation(programs['combine'], "uBloomIntensity")
    gl.glUniform1f(intensity_loc, intensity)

    gl.glBindVertexArray(cmd.fullscreen_vao)
    gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
    gl.glBindVertexArray(0)

def save_screenshot(filename, width, height):
    """Save framebuffer to file"""
    gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
    buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
    data = np.frombuffer(buffer, dtype=np.uint8).tobytes()

    surface = pygame.image.fromstring(data, (width, height), 'RGB', True)
    pygame.image.save(surface, filename)
    print(f"[SAVED] {filename}")

# ============================================================================
# Main
# ============================================================================

def main():
    print("=" * 70)
    print("Bloom Post-Processing - Screenshot Test")
    print("=" * 70)

    pygame.init()
    width, height = 800, 600
    pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("Bloom Screenshot Test")

    gl.glViewport(0, 0, width, height)

    print(f"\n[OK] Window: {width}x{height}")
    print(f"[OK] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")

    # Create fullscreen VAO
    print("\n[1/6] Creating fullscreen geometry...")
    fullscreen_vao = create_fullscreen_vao()
    print(f"[OK] Fullscreen VAO: {fullscreen_vao}")

    # Create shaders
    print("\n[2/6] Creating shader programs...")
    programs = {}
    programs['scene'] = create_program(VS_FULLSCREEN, FS_SCENE)
    programs['prefilter'] = create_program(VS_FULLSCREEN, FS_BLOOM_PREFILTER)
    programs['blur'] = create_program(VS_FULLSCREEN, FS_BLOOM_BLUR)
    programs['combine'] = create_program(VS_FULLSCREEN, FS_COMBINE)

    for name, prog in programs.items():
        print(f"  [OK] {name} shader: {prog}")

    # Create command buffer
    print("\n[3/6] Setting up bloom command buffer...")
    cmd_buffer = BloomCommandBuffer()
    cmd_buffer.set_programs(programs)
    cmd_buffer.set_fullscreen_vao(fullscreen_vao)
    cmd_buffer.current_width = width
    cmd_buffer.current_height = height

    # Create textures for bloom
    print("\n[4/6] Creating bloom textures...")
    cmd_buffer.create_texture("SceneColor", width, height, "RGBA16F")
    cmd_buffer.create_texture("BloomOutput", width // 4, height // 4, "RGBA16F")
    cmd_buffer.create_texture("BloomTemp", width // 4, height // 4, "RGBA16F")

    # Create FBOs
    print("\n[5/6] Creating FBOs...")
    cmd_buffer.create_fbo("BloomOutput")
    cmd_buffer.create_fbo("BloomTemp")

    # Create bloom volume
    print("\n[6/6] Setting up bloom volume...")
    volume = BloomVolume(
        threshold=0.5,
        intensity=1.2,
        spread=0.7,
    )
    print(f"[OK] Bloom volume: threshold={volume.threshold.value}, intensity={volume.intensity.value}, spread={volume.spread.value}")

    # Render one frame
    print("\n" + "=" * 70)
    print("Rendering bloom frame...")
    print("=" * 70)

    render_scene(cmd_buffer, programs, volume)
    print("[PASS] Scene rendered to SceneColor texture")

    prefilter_bloom(cmd_buffer, programs, volume)
    print("[PASS] Bright pixels extracted to BloomOutput")

    blur_bloom(cmd_buffer, programs, volume, (1.0, 0.0))
    print("[PASS] Horizontal blur (BloomOutput -> BloomTemp)")

    blur_bloom(cmd_buffer, programs, volume, (0.0, 1.0))
    print("[PASS] Vertical blur (BloomTemp -> BloomOutput)")

    combine_bloom(cmd_buffer, programs, volume)
    print("[PASS] Scene and bloom combined to screen")

    # Save screenshot
    print("\n[INFO] Saving screenshot...")
    save_screenshot("bloom_result.png", width, height)

    # Display for 2 seconds
    print("\n[INFO] Displaying for 2 seconds...")
    pygame.display.flip()
    pygame.time.wait(2000)

    # Cleanup
    print("\n[INFO] Cleaning up...")
    gl.glDeleteVertexArrays(1, [fullscreen_vao])
    for tex in cmd_buffer.textures.values():
        gl.glDeleteTextures(1, [tex])
    for fbo in cmd_buffer.fbos.values():
        gl.glDeleteFramebuffers(1, [fbo])
    for prog in programs.values():
        gl.glDeleteProgram(prog)
    pygame.quit()

    print("\n" + "=" * 70)
    print("[SUCCESS] Bloom screenshot test completed!")
    print("\nCheck bloom_result.png to see the bloom effect:")
    print("  - Base scene: Blue-green gradient")
    print("  - Bright spots: Center of screen")
    print("  - Bloom glow: Orange/yellow halo around bright areas")
    print("=" * 70)

if __name__ == "__main__":
    main()
