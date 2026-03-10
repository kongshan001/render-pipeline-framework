"""
Forced Display OpenGL Test - Multiple flip calls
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
    print("FORCED DISPLAY Test")
    print("=" * 70)

    # Init with specific flags
    pygame.init()
    width, height = 800, 600

    # Try different display settings
    pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF | pygame.HWSURFACE)
    pygame.display.set_caption("!!! YELLOW TRIANGLE TEST - CLICK ME !!!")

    # Bring window to front
    pygame.event.get()
    pygame.display.flip()

    gl.glViewport(0, 0, width, height)

    print(f"\n[INFO] Window size: {width}x{height}")
    print(f"[INFO] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")

    # Create simple program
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
    gl.glBindVertexArray(0)

    print("\n" + "=" * 70)
    print("!!! STARTING RENDER !!!")
    print("!!! You should see a BIG YELLOW TRIANGLE !!!")
    print("!!! Window title: 'YELLOW TRIANGLE TEST - CLICK ME' !!!")
    print("=" * 70)

    # Pre-warm renderer
    for i in range(3):
        gl.glClearColor(0.1, 0.1, 0.1, 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)
        pygame.display.flip()
        time.sleep(0.1)

    start = time.time()
    frame = 0

    try:
        while time.time() - start < 5.0:
            # Handle events
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    raise SystemExit
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        raise SystemExit
                elif event.type == pygame.ACTIVEEVENT:
                    print(f"[INFO] Window active event: gain={event.gain}")

            # Clear with BLACK background (high contrast)
            gl.glClearColor(0.0, 0.0, 0.0, 1.0)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)

            # Draw triangle
            gl.glUseProgram(program)
            gl.glBindVertexArray(vao)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
            gl.glBindVertexArray(0)

            # Force multiple flips
            pygame.display.flip()
            pygame.time.wait(1)
            pygame.display.flip()

            frame += 1

            if frame % 60 == 0:
                print(f"[Frame {frame}] Still rendering...")

    except SystemExit:
        print("\n[INFO] Exited by user")

    elapsed = time.time() - start
    print(f"\nRendered {frame} frames in {elapsed:.1f}s")
    print(f"Average: {frame/elapsed:.1f} FPS")

    gl.glDeleteVertexArrays(1, [vao])
    gl.glDeleteBuffers(1, [vbo])
    gl.glDeleteProgram(program)
    pygame.quit()

    print("\n" + "=" * 70)
    print("If you still see BLACK screen:")
    print("1. Check if window is visible (look at taskbar)")
    print("2. Try moving the window to another monitor")
    print("3. Check Windows display settings")
    print("4. Try running as administrator")
    print("=" * 70)


if __name__ == "__main__":
    main()
