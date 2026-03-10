"""
Direct OpenGL Test - Bypass Pipeline, call Pass directly
"""

import sys
sys.path.insert(0, '.')

from render_pipeline import RenderContext, RenderCamera
from render_pipeline.core.base import CommandBuffer
from render_pipeline.volume.base import VolumeParameter, VolumeBounds
from render_pipeline.volume import VolumeComponent, VolumeManager
from render_pipeline.feature import ScriptableRenderPass, PassEvent
import pygame
import OpenGL.GL as gl
import numpy as np
import time


# Very simple shaders
VERTEX_SHADER = """
#version 330 core
layout (location = 0) in vec3 aPos;
void main() {
    gl_Position = vec4(aPos, 1.0);
}
"""

FRAGMENT_SHADER = """
#version 330 core
out vec4 FragColor;
void main() {
    FragColor = vec4(1.0, 0.5, 0.0, 1.0);  // Orange
}
"""


def create_program(vs, fs):
    """Create shader program"""
    from OpenGL.GL import shaders

    try:
        shader_program = shaders.compileProgram(
            shaders.compileShader(vs, gl.GL_VERTEX_SHADER),
            shaders.compileShader(fs, gl.GL_FRAGMENT_SHADER)
        )
        return shader_program
    except Exception as e:
        print(f"[ERROR] Shader compilation failed: {e}")
        return None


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


class DirectCommandBuffer(CommandBuffer):
    """Direct OpenGL command buffer"""
    def __init__(self, program, vao):
        self.program = program
        self.vao = vao

    def draw_mesh(self, mesh, material, **kwargs): pass

    def set_render_target(self, target, depth=None):
        pass  # Default framebuffer

    def clear_render_target(self, clear_color=True, clear_depth=True, color=(0,0,0,1), depth=1.0):
        if clear_color:
            gl.glClearColor(*color)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    def draw_procedural(self, topology, vertex_count, **kwargs):
        gl.glUseProgram(self.program)
        gl.glBindVertexArray(self.vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, vertex_count)

    def blit(self, source, destination, material=None): pass
    def set_view_projection(self, view, projection): pass
    def set_shader_float(self, name, value): pass
    def set_shader_texture(self, name, texture): pass


class DirectRenderPass(ScriptableRenderPass):
    """Direct render pass"""
    def execute(self, context):
        cmd = context.command_buffer
        cmd.clear_render_target(color=(0.1, 0.1, 0.2, 1.0))
        cmd.draw_procedural("triangle", 3)


def main():
    print("=" * 70)
    print("Direct OpenGL Test - Bypassing Pipeline")
    print("=" * 70)

    # Init pygame and OpenGL
    pygame.init()
    width, height = 800, 600
    pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("Direct OpenGL Test - Should see orange triangle")

    gl.glViewport(0, 0, width, height)

    print(f"\n[OK] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")
    print(f"[OK] GPU: {gl.glGetString(gl.GL_RENDERER).decode()}")

    # Create shader
    print("\n[1/4] Creating shader program...")
    program = create_program(VERTEX_SHADER, FRAGMENT_SHADER)
    print(f"[OK] Program: {program}")

    # Create geometry
    print("[2/4] Creating triangle...")
    vertices = np.array([
         0.0,  0.5, 0.0,   # Top
        -0.5, -0.5, 0.0,   # Left
         0.5, -0.5, 0.0,   # Right
    ], dtype=np.float32)

    vao = gl.glGenVertexArrays(1)
    vbo = gl.glGenBuffers(1)

    gl.glBindVertexArray(vao)
    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
    gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes, vertices, gl.GL_STATIC_DRAW)

    gl.glVertexAttribPointer(0, 3, gl.GL_FLOAT, gl.GL_FALSE, 0, None)
    gl.glEnableVertexAttribArray(0)

    print(f"[OK] VAO: {vao}, VBO: {vbo}")

    # Create render pass
    print("[3/4] Creating render pass...")
    render_pass = DirectRenderPass()

    # Create volume manager
    print("[4/4] Setting up volume manager...")
    volume_manager = VolumeManager()
    volume = TestVolume(intensity=1.2)
    volume_manager.add_volume(volume)

    # Create command buffer
    cmd_buffer = DirectCommandBuffer(program, vao)

    # Create camera
    camera = RenderCamera(position=(0, 0, 3), rotation=(0, 0, 0, 1), fov=60)

    # Create render context
    print("\n" + "=" * 70)
    print("Starting render loop (3 seconds)")
    print("*** YOU SHOULD SEE AN ORANGE TRIANGLE ON DARK BLUE BACKGROUND ***")
    print("=" * 70)

    start_time = time.time()
    frame_count = 0

    while time.time() - start_time < 3.0:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                break
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    break

        # Create context manually
        volume_stack = volume_manager.get_stack(camera.position)
        context = RenderContext(
            camera=camera,
            command_buffer=cmd_buffer,
            volume_manager=volume_manager,
            width=width,
            height=height,
        )

        # Execute pass directly
        render_pass.execute(context)

        pygame.display.flip()
        frame_count += 1

    print(f"\nRendered {frame_count} frames in 3 seconds")
    print(f"Average FPS: {frame_count / 3.0:.1f}")

    # Cleanup
    gl.glDeleteVertexArrays(1, [vao])
    gl.glDeleteBuffers(1, [vbo])
    gl.glDeleteProgram(program)
    pygame.quit()

    print("\n[SUCCESS] Direct rendering test completed!")


if __name__ == "__main__":
    main()
