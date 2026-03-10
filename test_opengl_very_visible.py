"""
Very Visible OpenGL Test - Big triangle, bright colors
"""

import pygame
import OpenGL.GL as gl
import numpy as np
import time

# Simple shaders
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
    FragColor = vec4(1.0, 1.0, 0.0, 1.0);  // Bright yellow
}
"""


def create_shader(source, shader_type):
    shader = gl.glCreateShader(shader_type)
    gl.glShaderSource(shader, source)
    gl.glCompileShader(shader)
    return shader


def create_program(vs, fs):
    vertex = create_shader(vs, gl.GL_VERTEX_SHADER)
    fragment = create_shader(fs, gl.GL_FRAGMENT_SHADER)
    program = gl.glCreateProgram()
    gl.glAttachShader(program, vertex)
    gl.glAttachShader(program, fragment)
    gl.glLinkProgram(program)
    return program


def main():
    print("=" * 70)
    print("VERY Visible OpenGL Test")
    print("=" * 70)

    # Init pygame
    pygame.init()
    width, height = 800, 600
    pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("!!! BIG YELLOW TRIANGLE !!!")

    gl.glViewport(0, 0, width, height)

    print(f"\nOpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")
    print(f"GPU: {gl.glGetString(gl.GL_RENDERER).decode()}")

    # Create shader
    print("\nCreating shader...")
    program = create_program(VERTEX_SHADER, FRAGMENT_SHADER)
    print(f"Program: {program}")

    # Create BIG triangle - fills most of screen
    print("Creating BIG triangle...")
    vertices = np.array([
         0.0,  0.8, 0.0,   # Top
        -0.7, -0.6, 0.0,   # Left
         0.7, -0.6, 0.0,   # Right
    ], dtype=np.float32)

    vao = gl.glGenVertexArrays(1)
    vbo = gl.glGenBuffers(1)

    gl.glBindVertexArray(vao)
    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
    gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes, vertices, gl.GL_STATIC_DRAW)

    gl.glVertexAttribPointer(0, 3, gl.GL_FLOAT, gl.GL_FALSE, 0, None)
    gl.glEnableVertexAttribArray(0)

    print(f"VAO: {vao}, VBO: {vbo}")
    print(f"Triangle size: Top=(0, 0.8), Left=(-0.7, -0.6), Right=(0.7, -0.6)")

    # Main loop
    print("\n" + "=" * 70)
    print("!!! YOU SHOULD SEE A BIG BRIGHT YELLOW TRIANGLE !!!")
    print("!!! On a DARK BACKGROUND !!!")
    print("=" * 70)
    print("\nRunning for 5 seconds...")
    print("Press ESC to exit early\n")

    start_time = time.time()
    frame_count = 0

    clock = pygame.time.Clock()

    while time.time() - start_time < 5.0:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                break
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    print("\nExiting early...")
                    break

        # Clear with dark background
        gl.glClearColor(0.05, 0.05, 0.1, 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)

        # Draw triangle
        gl.glUseProgram(program)
        gl.glBindVertexArray(vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)

        # Force GPU to render
        gl.glFlush()
        gl.glFinish()

        # Show to screen
        pygame.display.flip()

        frame_count += 1

        # Print frame count every second
        if frame_count % 60 == 0:
            elapsed = time.time() - start_time
            fps = frame_count / elapsed
            print(f"Frame {frame_count}: {fps:.1f} FPS")

        clock.tick(60)

    # Final stats
    elapsed = time.time() - start_time
    fps = frame_count / elapsed

    print(f"\n" + "=" * 70)
    print(f"Rendered {frame_count} frames in {elapsed:.1f} seconds")
    print(f"Average FPS: {fps:.1f}")
    print("=" * 70)

    # Cleanup
    print("\nCleaning up...")
    gl.glDeleteVertexArrays(1, [vao])
    gl.glDeleteBuffers(1, [vbo])
    gl.glDeleteProgram(program)
    pygame.quit()

    print("\n[DONE] Test completed!")
    print("\nIf you STILL don't see a yellow triangle, there may be:")
    print("  1. A window focus issue (try clicking the window)")
    print("  2. A driver issue (update Intel GPU drivers)")
    print("  3. A display issue (try on a different monitor)")


if __name__ == "__main__":
    main()
