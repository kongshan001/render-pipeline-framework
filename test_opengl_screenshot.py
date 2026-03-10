"""
OpenGL Test with Screenshot - Saves the rendered image
"""

import pygame
import OpenGL.GL as gl
import numpy as np
import time
from PIL import Image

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

def save_screenshot(filename, width, height):
    """Save OpenGL framebuffer to image"""
    gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
    buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
    image = np.frombuffer(buffer, dtype=np.uint8).reshape(height, width, 3)

    # OpenGL renders upside down, flip it
    image = np.flipud(image)

    # Convert RGB to PIL Image and save
    img = Image.fromarray(image, 'RGB')
    img.save(filename)
    print(f"[SAVED] Screenshot saved to: {filename}")

def main():
    print("=" * 70)
    print("OpenGL Test with Screenshot")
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

    # Triangle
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

    # Render
    print("\n[1/3] Rendering frame...")
    gl.glClearColor(0.0, 0.0, 0.0, 1.0)  # Black background
    gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    gl.glUseProgram(program)
    gl.glBindVertexArray(vao)
    gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)

    print("[2/3] Saving screenshot...")
    save_screenshot("opengl_screenshot.png", width, height)

    print("[3/3] Displaying for 2 seconds...")
    pygame.display.flip()

    # Also try to show to user
    pygame.image.save(pygame.display.get_surface(), "pygame_screenshot.png")
    print("[SAVED] Also saved pygame surface to: pygame_screenshot.png")

    time.sleep(2)

    # Cleanup
    gl.glDeleteVertexArrays(1, [vao])
    gl.glDeleteBuffers(1, [vbo])
    gl.glDeleteProgram(program)
    pygame.quit()

    print("\n" + "=" * 70)
    print("Check the saved images:")
    print("  - opengl_screenshot.png (from OpenGL framebuffer)")
    print("  - pygame_screenshot.png (from pygame surface)")
    print("\nIf opengl_screenshot.png shows a YELLOW TRIANGLE on BLACK:")
    print("  => Rendering works! Display issue.")
    print("\nIf opengl_screenshot.png is ALL BLACK:")
    print("  => Rendering problem - driver or OpenGL issue.")
    print("=" * 70)


if __name__ == "__main__":
    main()
