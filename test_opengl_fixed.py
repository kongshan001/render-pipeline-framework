"""
Fixed OpenGL Test - With proper buffer swapping
"""

import pygame
import OpenGL.GL as gl
import numpy as np
import time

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

def main():
    print("=" * 70)
    print("FIXED OpenGL Test - Proper Buffer Swapping")
    print("=" * 70)

    pygame.init()
    width, height = 800, 600

    # Try different buffer strategies
    print("\n[INFO] Trying different buffer configurations...")

    # Option 1: Use SINGLE buffer instead of DOUBLE
    try:
        pygame.display.set_mode((width, height), pygame.OPENGL | pygame.SINGLEBUF)
        print("[OK] Created SINGLE buffer window")
        use_single_buffer = True
    except:
        pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
        print("[INFO] Using DOUBLE buffer (default)")
        use_single_buffer = False

    pygame.display.set_caption("FIXED: Yellow Triangle Test")

    gl.glViewport(0, 0, width, height)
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

    print("\n" + "=" * 70)
    print("Rendering with FIXED buffer swapping...")
    print("!!! You should NOW see a YELLOW TRIANGLE !!!")
    print("=" * 70)

    clock = pygame.time.Clock()
    frame = 0

    try:
        while frame < 300:  # 5 seconds at 60 FPS
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    raise SystemExit
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        raise SystemExit

            # Clear
            gl.glClearColor(0.0, 0.0, 0.0, 1.0)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)

            # Draw
            gl.glUseProgram(program)
            gl.glBindVertexArray(vao)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)

            # Force swap
            if use_single_buffer:
                gl.glFlush()
                pygame.display.update()
            else:
                pygame.display.flip()

            # Double-flip for good measure
            pygame.display.flip()

            # Small delay to ensure GPU processes
            pygame.time.wait(1)

            frame += 1

            if frame % 60 == 0:
                print(f"[Frame {frame}] Rendering...")

    except SystemExit:
        print("\n[INFO] Exited by user")

    gl.glDeleteVertexArrays(1, [vao])
    gl.glDeleteBuffers(1, [vbo])
    gl.glDeleteProgram(program)
    pygame.quit()

    print("\n" + "=" * 70)
    print("If you STILL see black screen, try:")
    print("1. Update Intel GPU drivers")
    print("2. Disable 'hardware acceleration' in browser/IDE")
    print("3. Run windowed instead of fullscreen")
    print("4. Check Windows display scaling settings")
    print("=" * 70)


if __name__ == "__main__":
    main()
