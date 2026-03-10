"""
Simple OpenGL Test - Renders for 3 seconds then exits
"""

import sys
sys.path.insert(0, '.')

from render_pipeline import Pipeline, RenderContext, RenderCamera
from render_pipeline.core.base import CommandBuffer, Priority
from render_pipeline.volume.base import VolumeBounds, VolumeParameter
from render_pipeline.volume import VolumeComponent
from render_pipeline.feature import RenderFeature, ScriptableRenderPass, PassEvent
import pygame
import OpenGL.GL as gl
import numpy as np
import time


# Shaders
VERTEX_SHADER = """
#version 330 core
layout (location = 0) in vec3 aPos;
layout (location = 1) in vec3 aColor;
out vec3 ourColor;
void main() {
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
void main() {
    FragColor = vec4(ourColor * uIntensity + uColorShift, 1.0);
}
"""


def compile_shader(source, shader_type):
    shader = gl.glCreateShader(shader_type)
    gl.glShaderSource(shader, source)
    gl.glCompileShader(shader)
    return shader


def create_program(vs, fs):
    vertex = compile_shader(vs, gl.GL_VERTEX_SHADER)
    fragment = compile_shader(fs, gl.GL_FRAGMENT_SHADER)
    program = gl.glCreateProgram()
    gl.glAttachShader(program, vertex)
    gl.glAttachShader(program, fragment)
    gl.glLinkProgram(program)
    return program


class TestVolume(VolumeComponent):
    def __init__(self, intensity=1.0):
        super().__init__()
        self.intensity = VolumeParameter(value=intensity)

    @classmethod
    def component_id(cls) -> str:
        return "TestVolume"

    @property
    def is_active(self) -> bool:
        return True

    def blend_with(self, other, weight):
        return self


class SimpleCommandBuffer(CommandBuffer):
    def __init__(self, program, vao):
        self.program = program
        self.vao = vao

    def draw_mesh(self, mesh, material, **kwargs): pass
    def set_render_target(self, target, depth=None): pass

    def clear_render_target(self, clear_color=True, clear_depth=True, color=(0,0,0,1), depth=1.0):
        if clear_color:
            gl.glClearColor(*color)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    def draw_procedural(self, topology, vertex_count, **kwargs):
        gl.glUseProgram(self.program)
        gl.glBindVertexArray(self.vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)

    def blit(self, source, destination, material=None): pass
    def set_view_projection(self, view, projection): pass

    def set_shader_float(self, name, value):
        gl.glUseProgram(self.program)
        loc = gl.glGetUniformLocation(self.program, name)
        gl.glUniform1f(loc, value)

    def set_shader_texture(self, name, texture): pass


class RenderPass(ScriptableRenderPass):
    def execute(self, context):
        cmd = context.command_buffer
        cmd.clear_render_target(color=(0.1, 0.1, 0.15, 1.0))

        vol = context.get_volume_component(TestVolume)
        intensity = vol.intensity.value if vol else 1.0

        cmd.set_shader_float("uIntensity", intensity)
        cmd.draw_procedural("triangle", 3)


class TestFeature(RenderFeature):
    def __init__(self):
        super().__init__("TestFeature")
        self.add_pass(RenderPass())

    def inject_passes(self, builder, context): pass


def main():
    print("=" * 60)
    print("Simple OpenGL Rendering Test")
    print("=" * 60)

    # Init pygame
    pygame.init()
    width, height = 800, 600
    pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("OpenGL Test - Should see colored triangle")

    gl.glViewport(0, 0, width, height)

    print(f"[OK] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")
    print(f"[OK] GPU: {gl.glGetString(gl.GL_RENDERER).decode()}")

    # Create shaders
    print("\n[1/6] Creating shader program...")
    program = create_program(VERTEX_SHADER, FRAGMENT_SHADER)
    print(f"[OK] Shader program: {program}")

    # Create geometry
    print("[2/6] Creating triangle geometry...")
    vertices = np.array([
         0.0,  0.5, 0.0,   1.0, 0.0, 0.0,  # Top - Red
        -0.5, -0.5, 0.0,   0.0, 1.0, 0.0,  # Left - Green
         0.5, -0.5, 0.0,   0.0, 0.0, 1.0,  # Right - Blue
    ], dtype=np.float32)

    vao = gl.glGenVertexArrays(1)
    vbo = gl.glGenBuffers(1)

    gl.glBindVertexArray(vao)
    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
    gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes, vertices, gl.GL_STATIC_DRAW)

    gl.glVertexAttribPointer(0, 3, gl.GL_FLOAT, gl.GL_FALSE, 24, None)
    gl.glEnableVertexAttribArray(0)
    gl.glVertexAttribPointer(1, 3, gl.GL_FLOAT, gl.GL_FALSE, 24, ctypes.c_void_p(12))
    gl.glEnableVertexAttribArray(1)

    print(f"[OK] VAO: {vao}, VBO: {vbo}")

    # Setup color shift uniform
    color_shift_loc = gl.glGetUniformLocation(program, "uColorShift")
    gl.glUseProgram(program)
    gl.glUniform3f(color_shift_loc, 0.2, 0.1, 0.0)

    # Create pipeline
    print("[3/6] Creating render pipeline...")
    pipeline = Pipeline()

    print("[4/6] Adding volume and feature...")
    pipeline.add_volume(TestVolume(intensity=1.2))
    pipeline.add_feature(TestFeature())
    pipeline.setup()

    # Create camera
    print("[5/6] Creating camera...")
    camera = RenderCamera(position=(0, 0, 3), rotation=(0, 0, 0, 1), fov=60)

    # Create command buffer
    cmd_buffer = SimpleCommandBuffer(program, vao)

    print("[6/6] Starting render loop (3 seconds)...")
    print("\n*** YOU SHOULD SEE A COLORED TRIANGLE ON SCREEN ***")
    print("*** Red on top, Green on left, Blue on right ***")
    print("=" * 60)

    start_time = time.time()
    frame_count = 0

    while time.time() - start_time < 3.0:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                break

        context = pipeline.begin_frame(camera, cmd_buffer, width, height)
        pipeline.execute(context)
        pipeline.end_frame(context)

        pygame.display.flip()
        frame_count += 1

    print(f"\nRendered {frame_count} frames in 3 seconds")
    print(f"Average FPS: {frame_count / 3.0:.1f}")

    # Cleanup
    gl.glDeleteVertexArrays(1, [vao])
    gl.glDeleteBuffers(1, [vbo])
    gl.glDeleteProgram(program)
    pygame.quit()

    print("\n" + "=" * 60)
    print("[SUCCESS] Test completed!")
    print("=" * 60)


if __name__ == "__main__":
    import ctypes
    main()
