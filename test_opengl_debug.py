"""
Debug OpenGL Test - With detailed logging
"""

import sys
sys.path.insert(0, '.')

from render_pipeline import Pipeline, RenderContext, RenderCamera
from render_pipeline.core.base import CommandBuffer, Priority
from render_pipeline.volume.base import VolumeParameter
from render_pipeline.volume import VolumeComponent
from render_pipeline.feature import RenderFeature, ScriptableRenderPass, PassEvent
import pygame
import OpenGL.GL as gl
import OpenGL.GLU as glu
import numpy as np
import time
import ctypes


# Simpler shaders - just output solid color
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
    FragColor = vec4(1.0, 0.5, 0.0, 1.0);  // Orange color
}
"""


def check_gl_error(msg):
    """Check for OpenGL errors"""
    err = gl.glGetError()
    if err != gl.GL_NO_ERROR:
        print(f"[OpenGL ERROR at '{msg}']: {err}")
        return False
    return True


def compile_shader(source, shader_type):
    """Compile shader with error checking"""
    shader = gl.glCreateShader(shader_type)
    gl.glShaderSource(shader, source)
    gl.glCompileShader(shader)

    # Check compile status
    status = gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS)
    if not status:
        log = gl.glGetShaderInfoLog(shader)
        print(f"[ERROR] Shader compilation failed:\n{log.decode()}")
        return None

    print(f"[OK] Shader compiled (type={shader_type})")
    return shader


def create_program(vs_source, fs_source):
    """Create shader program with error checking"""
    vertex_shader = compile_shader(vs_source, gl.GL_VERTEX_SHADER)
    fragment_shader = compile_shader(fs_source, gl.GL_FRAGMENT_SHADER)

    if not vertex_shader or not fragment_shader:
        return None

    program = gl.glCreateProgram()
    gl.glAttachShader(program, vertex_shader)
    gl.glAttachShader(program, fragment_shader)
    gl.glLinkProgram(program)

    # Check link status
    status = gl.glGetProgramiv(program, gl.GL_LINK_STATUS)
    if not status:
        log = gl.glGetProgramInfoLog(program)
        print(f"[ERROR] Program linking failed:\n{log.decode()}")
        return None

    gl.glDeleteShader(vertex_shader)
    gl.glDeleteShader(fragment_shader)

    print(f"[OK] Shader program created: {program}")
    return program


class TestVolume(VolumeComponent):
    def __init__(self):
        super().__init__()

    @classmethod
    def component_id(cls) -> str:
        return "TestVolume"

    @property
    def is_active(self) -> bool:
        return True

    def blend_with(self, other, weight):
        return self


class DebugCommandBuffer(CommandBuffer):
    def __init__(self, program, vao):
        self.program = program
        self.vao = vao

    def draw_mesh(self, mesh, material, **kwargs):
        print(f"  [CMD] draw_mesh: {mesh}")

    def set_render_target(self, target, depth=None):
        if target is None:
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
            print(f"  [CMD] set_render_target: default framebuffer")

    def clear_render_target(self, clear_color=True, clear_depth=True, color=(0,0,0,1), depth=1.0):
        if clear_color:
            gl.glClearColor(*color)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)
            print(f"  [CMD] clear: color={color}")

    def draw_procedural(self, topology, vertex_count, **kwargs):
        print(f"  [CMD] draw_procedural: {topology}, {vertex_count} vertices")

        gl.glUseProgram(self.program)
        gl.glBindVertexArray(self.vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, vertex_count)
        gl.glBindVertexArray(0)

        check_gl_error("draw_procedural")

    def blit(self, source, destination, material=None):
        print(f"  [CMD] blit: {source} -> {destination}")

    def set_view_projection(self, view, projection):
        print(f"  [CMD] set_view_projection")

    def set_shader_float(self, name, value):
        print(f"  [CMD] set_shader_float: {name}={value}")

    def set_shader_texture(self, name, texture):
        print(f"  [CMD] set_shader_texture: {name}")


class SimpleRenderPass(ScriptableRenderPass):
    def execute(self, context):
        print(f"\n  [PASS {self.name}] Executing...")

        cmd = context.command_buffer

        # Clear with dark blue color
        cmd.clear_render_target(color=(0.1, 0.1, 0.2, 1.0))

        # Draw triangle
        cmd.draw_procedural("triangle", 3)

        print(f"  [PASS {self.name}] Done")


class SimpleFeature(RenderFeature):
    def __init__(self):
        super().__init__("SimpleFeature")
        self.add_pass(SimpleRenderPass())

    def inject_passes(self, builder, context):
        print(f"\n  [FEATURE] Injecting passes...")


def main():
    print("=" * 70)
    print("Debug OpenGL Rendering Test")
    print("=" * 70)

    # Init pygame
    print("\n[1/8] Initializing pygame...")
    pygame.init()
    width, height = 800, 600
    pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("Debug OpenGL Test")
    print(f"[OK] Window: {width}x{height}")

    # Init OpenGL
    print("\n[2/8] Initializing OpenGL...")
    gl.glViewport(0, 0, width, height)
    print(f"[OK] Viewport: {width}x{height}")
    print(f"[OK] OpenGL Version: {gl.glGetString(gl.GL_VERSION).decode()}")
    print(f"[OK] GPU: {gl.glGetString(gl.GL_RENDERER).decode()}")
    print(f"[OK] GLSL Version: {gl.glGetString(gl.GL_SHADING_LANGUAGE_VERSION).decode()}")

    # Create shader program
    print("\n[3/8] Creating shader program...")
    program = create_program(VERTEX_SHADER, FRAGMENT_SHADER)
    if not program:
        print("[FATAL] Failed to create shader program!")
        return

    # Create triangle geometry
    print("\n[4/8] Creating triangle geometry...")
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

    # Position attribute at location 0
    gl.glVertexAttribPointer(0, 3, gl.GL_FLOAT, gl.GL_FALSE, 0, None)
    gl.glEnableVertexAttribArray(0)

    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
    gl.glBindVertexArray(0)

    print(f"[OK] VAO: {vao}, VBO: {vbo}")
    print(f"[OK] Triangle vertices: {vertices.tolist()}")

    check_gl_error("geometry setup")

    # Create pipeline
    print("\n[5/8] Creating render pipeline...")
    pipeline = Pipeline()

    # Add volume
    print("\n[6/8] Adding volume...")
    pipeline.add_volume(TestVolume())

    # Add feature
    print("\n[7/8] Adding feature...")
    pipeline.add_feature(SimpleFeature())
    pipeline.setup()

    # Create camera
    camera = RenderCamera(position=(0, 0, 3), rotation=(0, 0, 0, 1), fov=60)

    # Create command buffer
    cmd_buffer = DebugCommandBuffer(program, vao)

    # Render loop
    print("\n[8/8] Starting render loop...")
    print("\n*** YOU SHOULD SEE AN ORANGE TRIANGLE ON DARK BLUE BACKGROUND ***")
    print("=" * 70)

    running = True
    frame_count = 0
    start_time = time.time()

    while running and frame_count < 180:  # Run for 3 seconds at 60 FPS
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False

        print(f"\n[FRAME {frame_count}]")
        context = pipeline.begin_frame(camera, cmd_buffer, width, height)
        pipeline.execute(context)
        pipeline.end_frame(context)

        pygame.display.flip()
        pygame.time.wait(10)

        frame_count += 1

        if time.time() - start_time > 3.0:
            break

    elapsed = time.time() - start_time
    fps = frame_count / elapsed

    print(f"\n" + "=" * 70)
    print(f"Rendered {frame_count} frames in {elapsed:.2f} seconds")
    print(f"Average FPS: {fps:.1f}")
    print("=" * 70)

    # Cleanup
    print("\n[INFO] Cleaning up...")
    gl.glDeleteVertexArrays(1, [vao])
    gl.glDeleteBuffers(1, [vbo])
    gl.glDeleteProgram(program)
    pygame.quit()

    print("\n[DONE] Test completed!")


if __name__ == "__main__":
    main()
