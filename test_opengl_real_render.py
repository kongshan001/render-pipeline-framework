"""
Real OpenGL Rendering Test with Visible Output
Creates actual visible geometry with shaders and vertex data
"""

import sys
sys.path.insert(0, '.')

from render_pipeline import (
    Pipeline,
    RenderContext,
    RenderCamera,
)
from render_pipeline.core.base import CommandBuffer, Priority
from render_pipeline.volume.base import VolumeBounds, VolumeParameter
from render_pipeline.volume import VolumeComponent
from render_pipeline.feature import RenderFeature, ScriptableRenderPass, PassEvent

import pygame
import OpenGL.GL as gl
import ctypes
import numpy as np


# ============================================================================
# Shader Source Code
# ============================================================================

VERTEX_SHADER = """
#version 330 core
layout (location = 0) in vec3 aPos;
layout (location = 1) in vec3 aColor;

out vec3 ourColor;

uniform float uTime;

void main()
{
    gl_Position = vec4(aPos, 1.0);
    ourColor = aColor;
}
"""

FRAGMENT_SHADER = """
#version 330 core
in vec3 ourColor;
out vec4 FragColor;

uniform float uIntensity;
uniform vec3 uColorShift;

void main()
{
    FragColor = vec4(ourColor * uIntensity + uColorShift, 1.0);
}
"""


# ============================================================================
# Shader Utilities
# ============================================================================

def compile_shader(source, shader_type):
    """Compile OpenGL shader"""
    shader = gl.glCreateShader(shader_type)
    gl.glShaderSource(shader, source)
    gl.glCompileShader(shader)

    # Check compile errors
    success = gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS)
    if not success:
        info_log = gl.glGetShaderInfoLog(shader)
        print(f"[ERROR] Shader compilation failed: {info_log}")
        return None

    return shader


def create_shader_program(vs_source, fs_source):
    """Create OpenGL shader program"""
    vertex_shader = compile_shader(vs_source, gl.GL_VERTEX_SHADER)
    fragment_shader = compile_shader(fs_source, gl.GL_FRAGMENT_SHADER)

    if not vertex_shader or not fragment_shader:
        return None

    program = gl.glCreateProgram()
    gl.glAttachShader(program, vertex_shader)
    gl.glAttachShader(program, fragment_shader)
    gl.glLinkProgram(program)

    # Check link errors
    success = gl.glGetProgramiv(program, gl.GL_LINK_STATUS)
    if not success:
        info_log = gl.glGetProgramInfoLog(program)
        print(f"[ERROR] Shader linking failed: {info_log}")
        return None

    gl.glDeleteShader(vertex_shader)
    gl.glDeleteShader(fragment_shader)

    return program


# ============================================================================
# Triangle Geometry Data
# ============================================================================

# Triangle vertices with position and color
TRIANGLE_VERTICES = np.array([
    # Position          # Color
     0.0,  0.5, 0.0,    1.0, 0.0, 0.0,  # Top - Red
    -0.5, -0.5, 0.0,    0.0, 1.0, 0.0,  # Left - Green
     0.5, -0.5, 0.0,    0.0, 0.0, 1.0,  # Right - Blue
], dtype=np.float32)


# ============================================================================
# Test Volume
# ============================================================================

class ColorShiftVolume(VolumeComponent):
    """Volume that controls color shift"""

    def __init__(self, intensity=1.0, red_shift=0.0, green_shift=0.0, blue_shift=0.0):
        super().__init__()
        self.intensity = VolumeParameter(value=intensity)
        self.red_shift = VolumeParameter(value=red_shift)
        self.green_shift = VolumeParameter(value=green_shift)
        self.blue_shift = VolumeParameter(value=blue_shift)

    @classmethod
    def component_id(cls) -> str:
        return "ColorShiftVolume"

    @property
    def is_active(self) -> bool:
        return self.intensity.value > 0

    def blend_with(self, other, weight: float):
        return self


# ============================================================================
# Real OpenGL Command Buffer
# ============================================================================

class RealOpenGLCommandBuffer(CommandBuffer):
    """Command buffer that actually executes OpenGL commands"""

    def __init__(self, shader_program):
        self.shader_program = shader_program
        self._vao = None
        self._vbo = None
        self._setup_geometry()

    def _setup_geometry(self):
        """Setup VAO and VBO for triangle"""
        self._vao = gl.glGenVertexArrays(1)
        self._vbo = gl.glGenBuffers(1)

        gl.glBindVertexArray(self._vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self._vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, TRIANGLE_VERTICES.nbytes, TRIANGLE_VERTICES, gl.GL_STATIC_DRAW)

        # Position attribute
        gl.glVertexAttribPointer(0, 3, gl.GL_FLOAT, gl.GL_FALSE, 6 * 4, ctypes.c_void_p(0))
        gl.glEnableVertexAttribArray(0)

        # Color attribute
        gl.glVertexAttribPointer(1, 3, gl.GL_FLOAT, gl.GL_FALSE, 6 * 4, ctypes.c_void_p(12))
        gl.glEnableVertexAttribArray(1)

        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
        gl.glBindVertexArray(0)

        print(f"[OpenGL] VAO={self._vao}, VBO={self._vbo} created")

    def draw_mesh(self, mesh, material, **kwargs):
        pass  # Not used in this simple test

    def draw_procedural(self, topology, vertex_count, **kwargs):
        """Actually draw the triangle"""
        gl.glUseProgram(self.shader_program)
        gl.glBindVertexArray(self._vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        gl.glBindVertexArray(0)

    def set_render_target(self, target, depth=None):
        if target is None:
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    def clear_render_target(self, clear_color=True, clear_depth=True, color=(0,0,0,1), depth=1.0):
        flags = 0
        if clear_color:
            flags |= gl.GL_COLOR_BUFFER_BIT
            gl.glClearColor(*color)
        if clear_depth:
            flags |= gl.GL_DEPTH_BUFFER_BIT
        if flags:
            gl.glClear(flags)

    def blit(self, source, destination, material=None):
        pass

    def set_view_projection(self, view, projection):
        pass

    def set_shader_float(self, name, value):
        gl.glUseProgram(self.shader_program)
        location = gl.glGetUniformLocation(self.shader_program, name)
        gl.glUniform1f(location, value)

    def set_shader_texture(self, name, texture):
        pass

    def cleanup(self):
        """Cleanup OpenGL resources"""
        if self._vao:
            gl.glDeleteVertexArrays(1, [self._vao])
        if self._vbo:
            gl.glDeleteBuffers(1, [self._vbo])


# ============================================================================
# Render Pass
# ============================================================================

class TriangleRenderPass(ScriptableRenderPass):
    """Pass that renders a colored triangle"""

    def __init__(self):
        super().__init__("TriangleRenderPass", PassEvent.OPAQUE, Priority.NORMAL)
        self.color_shift = (0.0, 0.0, 0.0)
        self.intensity = 1.0

    def execute(self, context):
        cmd = context.command_buffer

        # Clear screen
        cmd.clear_render_target(color=(0.1, 0.1, 0.15, 1.0))

        # Get volume parameters
        vol = context.get_volume_component(ColorShiftVolume)
        if vol and vol.is_active:
            self.intensity = vol.intensity.value
            self.color_shift = (
                vol.red_shift.value,
                vol.green_shift.value,
                vol.blue_shift.value
            )
            print(f"    [TriangleRenderPass] Volume active: intensity={self.intensity:.2f}, shift={self.color_shift}")
        else:
            print(f"    [TriangleRenderPass] Using default values")

        # Set shader uniforms
        cmd.set_shader_float("uIntensity", self.intensity)
        cmd.set_shader_float("uColorShift", self.color_shift[0])
        cmd.set_shader_float("uColorShift", self.color_shift[1])
        cmd.set_shader_float("uColorShift", self.color_shift[2])

        # Draw triangle
        cmd.draw_procedural("triangle", 3)


# ============================================================================
# Render Feature
# ============================================================================

class TriangleFeature(RenderFeature):
    """Feature that renders a triangle"""

    def __init__(self):
        super().__init__("TriangleFeature")
        self.render_pass = TriangleRenderPass()
        self.add_pass(self.render_pass)

    def inject_passes(self, builder, context):
        pass


# ============================================================================
# Main Test
# ============================================================================

def test_real_opengl_rendering():
    """Test with actual visible OpenGL rendering"""

    print("=" * 70)
    print("Real OpenGL Rendering Test")
    print("=" * 70)

    # Initialize pygame
    pygame.init()
    width, height = 800, 600
    pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("Render Pipeline - Real Rendering Test")

    # Initialize OpenGL
    gl.glViewport(0, 0, width, height)
    gl.glClearColor(0.1, 0.1, 0.15, 1.0)

    print(f"[OK] OpenGL Version: {gl.glGetString(gl.GL_VERSION).decode()}")
    print(f"[OK] GPU: {gl.glGetString(gl.GL_RENDERER).decode()}")

    # Create shader program
    print("\n[Step 1] Creating shader program...")
    shader_program = create_shader_program(VERTEX_SHADER, FRAGMENT_SHADER)
    if not shader_program:
        print("[ERROR] Failed to create shader program")
        return
    print(f"[OK] Shader program created: {shader_program}")

    # Create pipeline
    print("\n[Step 2] Creating render pipeline...")
    pipeline = Pipeline()

    # Add volume
    print("[Step 3] Adding color shift volume...")
    volume = ColorShiftVolume(
        intensity=1.2,
        red_shift=0.2,
        green_shift=0.1,
        blue_shift=0.0,
    )
    volume.bounds = VolumeBounds(center=(0, 0, 0), size=(100, 100, 100))
    pipeline.add_volume(volume)

    # Add feature
    print("[Step 4] Adding triangle feature...")
    feature = TriangleFeature()
    pipeline.add_feature(feature)

    # Setup
    print("[Step 5] Setting up pipeline...")
    pipeline.setup()

    # Create command buffer
    print("[Step 6] Creating OpenGL command buffer...")
    cmd_buffer = RealOpenGLCommandBuffer(shader_program)

    # Create camera
    print("[Step 7] Creating camera...")
    camera = RenderCamera(
        position=(0.0, 0.0, 3.0),
        rotation=(0.0, 0.0, 0.0, 1.0),
        fov=60.0,
    )

    print("\n" + "=" * 70)
    print("Starting Render Loop")
    print("=" * 70)
    print("\nYou should see a colored triangle on screen!")
    print("The triangle's color will shift based on the volume parameters.")
    print("\nPress ESC or close window to exit.")

    clock = pygame.time.Clock()
    running = True
    frame_count = 0

    while running:
        # Handle events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False

        # Render frame
        context = pipeline.begin_frame(
            camera=camera,
            command_buffer=cmd_buffer,
            width=width,
            height=height,
        )

        pipeline.execute(context)
        pipeline.end_frame(context)

        # Display
        pygame.display.flip()
        clock.tick(60)

        frame_count += 1

        # Update volume parameters every 60 frames (1 second)
        if frame_count % 60 == 0:
            # Animate color shift
            import math
            time_val = frame_count / 60.0
            volume.red_shift.value = 0.3 * math.sin(time_val * 0.5)
            volume.green_shift.value = 0.3 * math.cos(time_val * 0.3)
            volume.blue_shift.value = 0.3 * math.sin(time_val * 0.7 + 1.0)

        # Print stats every 120 frames
        if frame_count % 120 == 0:
            print(f"\n[Frame {frame_count}] FPS: {clock.get_fps():.1f}")
            print(f"  Volume - Red: {volume.red_shift.value:.2f}, "
                  f"Green: {volume.green_shift.value:.2f}, "
                  f"Blue: {volume.blue_shift.value:.2f}")

    # Cleanup
    print("\n[INFO] Cleaning up...")
    cmd_buffer.cleanup()
    gl.glDeleteProgram(shader_program)
    pygame.quit()

    print("\n" + "=" * 70)
    print(f"[SUCCESS] Rendered {frame_count} frames successfully!")
    print("=" * 70)


if __name__ == "__main__":
    test_real_opengl_rendering()
