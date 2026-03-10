"""
OpenGL Screenshot Test - Using pygame for saving
"""

import pygame
import OpenGL.GL as gl
import numpy as np
import time
import os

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
    FragColor = vec4(1.0, 1.0, 0.0, 1.0);  // Yellow
}
"""

def save_framebuffer(filename, width, height):
    """Save framebuffer to file"""
    gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
    buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
    data = np.frombuffer(buffer, dtype=np.uint8).tobytes()

    # Create surface from data
    surface = pygame.image.fromstring(data, (width, height), 'RGB', True)
    pygame.image.save(surface, filename)
    print(f"[SAVED] {filename}")

def main():
    print("=" * 70)
    print("OpenGL Screenshot Test v2")
    print("=" * 70)

    pygame.init()
    width, height = 800, 600
    pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("Screenshot Test")

    gl.glViewport(0, 0, width, height)

    print(f"\n[INFO] Window: {width}x{height}")
    print(f"[INFO] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")

    # Create shader
    vs = gl.glCreateShader(gl.GL_VERTEX_SHADER)
    gl.glShaderSource(vs, VERTEX_SHADER)
    gl.glCompileShader(vs)

    fs = gl.glCreateShader(gl.GL_FRAGMENT_SHADER)
    gl.glShaderSource(fs, FRAGMENT_SHADER)
    gl.glCompileShader(fs)

    program = gl.glCreateProgram()
    gl.glAttachShader(program, vs)
    gl.glAttachShader(program, fs)
    gl.glLinkProgram(program)

    # Big triangle
    vertices = np.array([
         0.0,  0.9, 0.0,
        -0.8, -0.7, 0.0,
         0.8, -0.7, 0.0,
    ], dtype=np.float32)

    vao = gl.glGenVertexArrays(1)
    vbo = gl.glGenBuffers(1)

    gl.glBindVertexArray(vao)
    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
    gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes, vertices, gl.GL_STATIC_DRAW)
    gl.glVertexAttribPointer(0, 3, gl.GL_FLOAT, gl.GL_FALSE, 0, None)
    gl.glEnableVertexAttribArray(0)

    print("\n[1/4] Rendering scene...")
    # Black background
    gl.glClearColor(0.0, 0.0, 0.0, 1.0)
    gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    # Draw yellow triangle
    gl.glUseProgram(program)
    gl.glBindVertexArray(vao)
    gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)

    print("[2/4] Saving framebuffer screenshot...")
    save_framebuffer("opengl_framebuffer.png", width, height)

    print("[3/4] Saving pygame surface...")
    surface = pygame.display.get_surface()
    pygame.image.save(surface, "pygame_surface.png")
    print("[SAVED] pygame_surface.png")

    print("[4/4] Displaying for 2 seconds...")
    pygame.display.flip()
    pygame.time.wait(2000)

    # Cleanup
    gl.glDeleteVertexArrays(1, [vao])
    gl.glDeleteBuffers(1, [vbo])
    gl.glDeleteProgram(program)
    pygame.quit()

    print("\n" + "=" * 70)
    print("Screenshots saved:")
    print("  - opengl_framebuffer.png (direct from OpenGL)")
    print("  - pygame_surface.png (from pygame window)")
    print("\nPlease check these images to see if rendering works!")
    print("=" * 70)


if __name__ == "__main__":
    main()
