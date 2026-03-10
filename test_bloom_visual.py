"""
Bloom Post-Processing - Real Visual Effects
Multiple passes with FBOs for actual bloom rendering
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
import OpenGL.GL as shaders
import numpy as np
import ctypes
import time


# ============================================================================
# Shaders
# ============================================================================

# Fullscreen triangle vertex shader (used for all passes)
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

# Scene rendering shader
FS_SCENE = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform vec3 uColor;
void main() {
    // Create a pattern to see
    vec2 uv = vTexCoord * 2.0 - 1.0;
    float dist = length(uv);
    vec3 color = uColor * (1.0 - dist * 0.5);

    // Add bright spots
    float spot = smoothstep(0.3, 0.0, dist - 0.5) * smoothstep(0.3, 0.0, dist - 0.5);
    color += vec3(2.0, 2.0, 1.5) * spot;

    FragColor = vec4(color, 1.0);
}
"""

# Bloom prefilter shader (extract bright areas)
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

# Bloom blur shader (simple blur)
FS_BLOOM_BLUR = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform sampler2D uTexture;
uniform vec2 uDirection;
uniform float uSpread;
uniform float uIntensity;
void main() {
    vec2 texelSize = 1.0 / vec2(800, 600);  // Will be set dynamically
    vec3 result = vec3(0.0);

    // 5-tap Gaussian blur
    for(int i = -2; i <= 2; i++) {
        float weight = exp(-0.5 * float(i * i) / (uSpread * uSpread));
        vec2 offset = uDirection * texelSize * float(i);
        result += texture(uTexture, vTexCoord + offset).rgb * weight;
    }

    FragColor = vec4(result * uIntensity, 1.0);
}
"""

# Final combine shader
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
# Fullscreen Triangle Data
# ============================================================================

fullscreen_vertices = np.array([
    # Position (x, y)    # TexCoord (u, v)
    -1.0, -1.0,         0.0, 0.0,
     1.0, -1.0,         1.0, 0.0,
    -1.0,  1.0,         0.0, 1.0,
     1.0,  1.0,         1.0, 1.0,
], dtype=np.float32)


def create_fullscreen_vao():
    """Create VAO for fullscreen triangle"""
    vao = gl.glGenVertexArrays(1)
    vbo = gl.glGenBuffers(1)

    gl.glBindVertexArray(vao)
    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
    gl.glBufferData(gl.GL_ARRAY_BUFFER, fullscreen_vertices.nbytes,
                     fullscreen_vertices, gl.GL_STATIC_DRAW)

    # Position attribute
    gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 20, None)
    gl.glEnableVertexAttribArray(0)

    # TexCoord attribute
    gl.glVertexAttribPointer(1, 2, gl.GL_FLOAT, gl.GL_FALSE, 20, ctypes.c_void_p(8))
    gl.glEnableVertexAttribArray(1)

    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
    gl.glBindVertexArray(0)

    return vao


# ============================================================================
# Bloom Command Buffer with FBO support
# ============================================================================

class BloomCommandBuffer(CommandBuffer):
    """Command buffer with FBO and texture management"""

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
        """Create a texture for FBO"""
        tex_id = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, tex_id)

        # Set texture parameters
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)

        # Allocate texture
        internal_format = gl.GL_RGBA16F if format_type == "RGBA16F" else gl.GL_RGBA8
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, internal_format, width, height, 0,
                        gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)

        self.textures[name] = tex_id
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

        return tex_id

    def create_fbo(self, color_texture_name, depth_texture_name=None):
        """Create framebuffer with color attachment"""
        fbo = gl.glGenFramebuffers(1)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)

        # Attach color texture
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
        """Bind FBO or default framebuffer"""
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

    def blit(self, source, destination, material=None):
        """Render fullscreen quad with shader"""
        # This will be implemented by passes
        pass

    def set_view_projection(self, view, projection): pass

    def set_shader_float(self, name, value):
        """Set shader float uniform"""
        pass

    def set_shader_texture(self, name, texture):
        """Set shader texture uniform"""
        pass

    def bind_texture(self, program, name, texture_name):
        """Bind texture to shader"""
        gl.glUseProgram(program)
        tex_unit = 0
        gl.glActiveTexture(gl.GL_TEXTURE0 + tex_unit)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.textures[texture_name])
        loc = gl.glGetUniformLocation(program, name)
        gl.glUniform1i(loc, tex_unit)

    def bind_texture_to_unit(self, texture_name, unit):
        """Bind texture to specific unit"""
        gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.textures[texture_name])

    def draw_fullscreen_quad(self, program):
        """Draw fullscreen triangle"""
        gl.glUseProgram(program)
        gl.glBindVertexArray(self.fullscreen_vao)
        gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
        gl.glBindVertexArray(0)


# ============================================================================
# Bloom Render Passes
# ============================================================================

class SceneRenderPass(ScriptableRenderPass):
    """Render the base scene"""

    def __init__(self):
        super().__init__("SceneRenderPass", PassEvent.OPAQUE, Priority.HIGHEST)

    def execute(self, context):
        cmd = context.command_buffer

        # Bind default framebuffer
        cmd.set_render_target(None)
        cmd.clear_render_target(color=(0.0, 0.0, 0.0, 1.0))

        # Get bloom volume
        vol = context.get_volume_component(BloomVolume)
        color = (0.3, 0.6, 0.9) if not vol else (0.3, 0.6, 0.9)

        # Draw scene (fullscreen with shader)
        program = cmd.programs['scene']
        gl.glUseProgram(program)

        # Set color uniform
        color_loc = gl.glGetUniformLocation(program, "uColor")
        gl.glUniform3f(color_loc, *color)

        # Draw fullscreen quad
        gl.glBindVertexArray(cmd.fullscreen_vao)
        gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
        gl.glBindVertexArray(0)


class BloomPrefilterPass(ScriptableRenderPass):
    """Extract bright pixels for bloom"""

    def __init__(self):
        super().__init__("BloomPrefilter", PassEvent.POST_PROCESSING, Priority.NORMAL)

    def execute(self, context):
        cmd = context.command_buffer
        vol = context.get_volume_component(BloomVolume)

        # Bind scene texture and bloom FBO
        cmd.bind_texture(cmd.programs['prefilter'], "uTexture", "SceneColor")
        cmd.set_render_target("BloomOutput")
        cmd.clear_render_target(color=(0,0,0,1))

        # Set threshold
        threshold = vol.threshold.value if vol else 0.6
        threshold_loc = gl.glGetUniformLocation(cmd.programs['prefilter'], "uThreshold")
        gl.glUniform1f(threshold_loc, threshold)

        # Draw fullscreen quad
        gl.glBindVertexArray(cmd.fullscreen_vao)
        gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
        gl.glBindVertexArray(0)


class BloomBlurPass(ScriptableRenderPass):
    """Blur the bloom texture"""

    def __init__(self, direction=(1.0, 0.0), spread=1.0):
        super().__init__("BloomBlur", PassEvent.POST_PROCESSING, Priority.NORMAL)
        self.direction = direction
        self.spread = spread

    def execute(self, context):
        cmd = context.command_buffer
        vol = context.get_volume_component(BloomVolume)

        # Setup blur parameters
        spread = vol.spread.value if vol else 1.0
        intensity = vol.intensity.value if vol else 1.0

        program = cmd.programs['blur']
        gl.glUseProgram(program)

        # Bind texture (will ping-pong for horizontal/vertical blur)
        if self.direction[0] > 0.5:  # Horizontal blur
            cmd.bind_texture_to_unit("BloomOutput", 0)
            cmd.bind_texture(program, "uTexture", "BloomOutput")
        else:  # Vertical blur
            cmd.bind_texture_to_unit("BloomTemp", 0)
            cmd.bind_texture(program, "uTexture", "BloomTemp")

        # Set blur parameters
        dir_loc = gl.glGetUniformLocation(program, "uDirection")
        gl.glUniform2f(dir_loc, *self.direction)

        spread_loc = gl.glGetUniformLocation(program, "uSpread")
        gl.glUniform1f(spread_loc, spread)

        intensity_loc = gl.glGetUniformLocation(program, "uIntensity")
        gl.glUniform1f(intensity_loc, intensity)

        # Render to target (ping-pong)
        if self.direction[0] > 0.5:
            cmd.set_render_target("BloomTemp")
        else:
            cmd.set_render_target("BloomOutput")

        cmd.clear_render_target(color=(0,0,0,1))

        gl.glBindVertexArray(cmd.fullscreen_vao)
        gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
        gl.glBindVertexArray(0)


class BloomCombinePass(ScriptableRenderPass):
    """Combine scene and bloom"""

    def __init__(self):
        super().__init__("BloomCombine", PassEvent.AFTER_POST_PROCESSING, Priority.NORMAL)

    def execute(self, context):
        cmd = context.command_buffer
        vol = context.get_volume_component(BloomVolume)

        # Bind default framebuffer
        cmd.set_render_target(None)
        cmd.clear_render_target(color=(0.0, 0.0, 0.0, 1.0))

        # Bind scene and bloom textures
        cmd.bind_texture(cmd.programs['combine'], "uSceneTexture", "SceneColor")
        cmd.bind_texture_to_unit("BloomOutput", 1)
        cmd.bind_texture(cmd.programs['combine'], "uBloomTexture", "BloomOutput")

        # Set intensity
        intensity = vol.intensity.value if vol else 1.0
        intensity_loc = gl.glGetUniformLocation(cmd.programs['combine'], "uBloomIntensity")
        gl.glUniform1f(intensity_loc, intensity)

        # Draw fullscreen quad
        gl.glBindVertexArray(cmd.fullscreen_vao)
        gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
        gl.glBindVertexArray(0)


# ============================================================================
# Main Test
# ============================================================================

def main():
    print("=" * 70)
    print("Bloom Post-Processing Test - Real Visual Effects")
    print("=" * 70)

    # Init pygame
    pygame.init()
    width, height = 800, 600
    pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("Bloom Post-Processing Test")

    gl.glViewport(0, 0, width, height)

    print(f"\n[OK] Window: {width}x{height}")
    print(f"[OK] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")
    print(f"[OK] GPU: {gl.glGetString(gl.GL_RENDERER).decode()}")

    # Create fullscreen VAO (reused by all passes)
    print("\n[1/7] Creating fullscreen geometry...")
    fullscreen_vao = create_fullscreen_vao()
    print(f"[OK] Fullscreen VAO: {fullscreen_vao}")

    # Create shaders
    print("\n[2/7] Creating shader programs...")
    programs = {}
    programs['scene'] = create_program(VS_FULLSCREEN, FS_SCENE)
    programs['prefilter'] = create_program(VS_FULLSCREEN, FS_BLOOM_PREFILTER)
    programs['blur'] = create_program(VS_FULLSCREEN, FS_BLOOM_BLUR)
    programs['combine'] = create_program(VS_FULLSCREEN, FS_COMBINE)

    for name, prog in programs.items():
        print(f"  [OK] {name} shader: {prog}")

    # Create command buffer
    print("\n[3/7] Setting up bloom command buffer...")
    cmd_buffer = BloomCommandBuffer()
    cmd_buffer.set_programs(programs)
    cmd_buffer.set_fullscreen_vao(fullscreen_vao)
    cmd_buffer.current_width = width
    cmd_buffer.current_height = height

    # Create textures for bloom
    print("\n[4/7] Creating bloom textures...")
    cmd_buffer.create_texture("SceneColor", width, height, "RGBA16F")
    cmd_buffer.create_texture("BloomOutput", width // 4, height // 4, "RGBA16F")
    cmd_buffer.create_texture("BloomTemp", width // 4, height // 4, "RGBA16F")

    # Create FBOs
    print("\n[5/7] Creating FBOs...")
    cmd_buffer.create_fbo("BloomOutput")
    cmd_buffer.create_fbo("BloomTemp")

    # Create render passes
    print("\n[6/7] Creating render passes...")
    scene_pass = SceneRenderPass()
    prefilter_pass = BloomPrefilterPass()
    blur_h_pass = BloomBlurPass(direction=(1.0, 0.0), spread=1.0)
    blur_v_pass = BloomBlurPass(direction=(0.0, 1.0), spread=1.0)
    combine_pass = BloomCombinePass()

    # Create pipeline
    print("\n[7/7] Setting up bloom volume and pipeline...")
    volume = BloomVolume(
        threshold=0.5,      # Lower threshold to capture more light
        intensity=1.2,     # Strong bloom effect
        spread=0.7,         # Moderate blur
    )

    # Create camera
    camera = RenderCamera(position=(0, 0, 3), rotation=(0, 0, 0, 1), fov=60)

    # Create volume manager
    volume_manager = VolumeManager()
    volume_manager.add_volume(volume)

    # Main loop
    print("\n" + "=" * 70)
    print("Starting Bloom Rendering...")
    print("!!! You should see a BLUE-GREEN scene with YELLOW/ORANGE bloom !!!")
    print("=" * 70)

    clock = pygame.time.Clock()
    frame_count = 0
    start_time = time.time()

    try:
        while time.time() - start_time < 5.0:  # 5 seconds
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    raise SystemExit
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        raise SystemExit

            # Create context
            volume_stack = volume_manager.get_stack(camera.position)
            context = RenderContext(
                camera=camera,
                command_buffer=cmd_buffer,
                volume_manager=volume_manager,
                width=width,
                height=height,
            )

            # Execute bloom pipeline
            scene_pass.execute(context)
            prefilter_pass.execute(context)
            blur_h_pass.execute(context)
            blur_v_pass.execute(context)
            combine_pass.execute(context)

            pygame.display.flip()
            pygame.time.wait(10)

            frame_count += 1

            if frame_count % 60 == 0:
                fps = frame_count / (time.time() - start_time)
                print(f"[Frame {frame_count}] FPS: {fps:.1f} | Bloom intensity: {volume.intensity.value:.2f}")

    except SystemExit:
        print("\n[INFO] Exited by user")

    elapsed = time.time() - start_time
    fps = frame_count / elapsed if elapsed > 0 else 0

    print(f"\n" + "=" * 70)
    print(f"Rendered {frame_count} frames in {elapsed:.1f} seconds")
    print(f"Average FPS: {fps:.1f}")
    print("=" * 70)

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

    print("\n[SUCCESS] Bloom test completed!")
    print("\nYou should have seen:")
    print("  - Base scene: Blue-green gradient with bright spots")
    print("  - Bloom effect: Orange/yellow glow around bright areas")
    print("  - The bloom makes the bright spots 'glow'")


if __name__ == "__main__":
    main()
