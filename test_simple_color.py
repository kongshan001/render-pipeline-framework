"""
Simple Color Test - Direct screen rendering
测试直接在屏幕上绘制明显的颜色
"""

import pygame
import OpenGL.GL as gl
import numpy as np
import ctypes

print("=" * 70)
print("Simple Color Test - Direct Screen Rendering")
print("=" * 70)

pygame.init()
width, height = 800, 600
pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
pygame.display.set_caption("Simple Color Test")

gl.glViewport(0, 0, width, height)

print(f"\n[OK] Window: {width}x{height}")
print(f"[OK] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")

# ============================================================================
# Test 1: Solid Color Quad (RED)
# ============================================================================
print("\n[TEST 1] Rendering RED quad...")

# Create simple shader
vs = """
#version 330 core
layout (location = 0) in vec2 aPos;
void main() {
    gl_Position = vec4(aPos, 0.0, 1.0);
}
"""

fs = """
#version 330 core
out vec4 FragColor;
void main() {
    FragColor = vec4(1.0, 0.0, 0.0, 1.0);  // RED
}
"""

shader_vs = gl.glCreateShader(gl.GL_VERTEX_SHADER)
gl.glShaderSource(shader_vs, vs)
gl.glCompileShader(shader_vs)

shader_fs = gl.glCreateShader(gl.GL_FRAGMENT_SHADER)
gl.glShaderSource(shader_fs, fs)
gl.glCompileShader(shader_fs)

program = gl.glCreateProgram()
gl.glAttachShader(program, shader_vs)
gl.glAttachShader(program, shader_fs)
gl.glLinkProgram(program)

print(f"[OK] Program created: {program}")

# Big quad covering entire screen
vertices = np.array([
    -1.0, -1.0,
     1.0, -1.0,
    -1.0,  1.0,
     1.0,  1.0,
], dtype=np.float32)

vao = gl.glGenVertexArrays(1)
vbo = gl.glGenBuffers(1)

gl.glBindVertexArray(vao)
gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes, vertices, gl.GL_STATIC_DRAW)
gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 0, None)
gl.glEnableVertexAttribArray(0)
gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
gl.glBindVertexArray(0)

print(f"[OK] VAO: {vao}, VBO: {vbo}")

# Render RED
gl.glClearColor(0.0, 0.0, 0.0, 1.0)
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

gl.glUseProgram(program)
gl.glBindVertexArray(vao)
gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
gl.glBindVertexArray(0)

print("[RENDER] RED quad drawn to screen")
pygame.display.flip()
print("[FLIP] Buffer swapped")

print("\n[INFO] Displaying for 3 seconds...")
print("!!! YOU SHOULD SEE A RED SCREEN !!!")
pygame.time.wait(3000)

# Save screenshot
gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
data = np.frombuffer(buffer, dtype=np.uint8).tobytes()
surface = pygame.image.fromstring(data, (width, height), 'RGB', True)
pygame.image.save(surface, "test_red.png")
print("[SAVED] test_red.png")

# ============================================================================
# Test 2: GREEN
# ============================================================================
print("\n[TEST 2] Rendering GREEN quad...")

fs_green = """
#version 330 core
out vec4 FragColor;
void main() {
    FragColor = vec4(0.0, 1.0, 0.0, 1.0);  // GREEN
}
"""

shader_fs_green = gl.glCreateShader(gl.GL_FRAGMENT_SHADER)
gl.glShaderSource(shader_fs_green, fs_green)
gl.glCompileShader(shader_fs_green)

program_green = gl.glCreateProgram()
gl.glAttachShader(program_green, shader_vs)
gl.glAttachShader(program_green, shader_fs_green)
gl.glLinkProgram(program_green)

gl.glClearColor(0.0, 0.0, 0.0, 1.0)
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

gl.glUseProgram(program_green)
gl.glBindVertexArray(vao)
gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
gl.glBindVertexArray(0)

print("[RENDER] GREEN quad drawn to screen")
pygame.display.flip()
print("[FLIP] Buffer swapped")

print("\n[INFO] Displaying for 3 seconds...")
print("!!! YOU SHOULD SEE A GREEN SCREEN !!!")
pygame.time.wait(3000)

buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
data = np.frombuffer(buffer, dtype=np.uint8).tobytes()
surface = pygame.image.fromstring(data, (width, height), 'RGB', True)
pygame.image.save(surface, "test_green.png")
print("[SAVED] test_green.png")

# ============================================================================
# Test 3: BLUE
# ============================================================================
print("\n[TEST 3] Rendering BLUE quad...")

fs_blue = """
#version 330 core
out vec4 FragColor;
void main() {
    FragColor = vec4(0.0, 0.0, 1.0, 1.0);  // BLUE
}
"""

shader_fs_blue = gl.glCreateShader(gl.GL_FRAGMENT_SHADER)
gl.glShaderSource(shader_fs_blue, fs_blue)
gl.glCompileShader(shader_fs_blue)

program_blue = gl.glCreateProgram()
gl.glAttachShader(program_blue, shader_vs)
gl.glAttachShader(program_blue, shader_fs_blue)
gl.glLinkProgram(program_blue)

gl.glClearColor(0.0, 0.0, 0.0, 1.0)
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

gl.glUseProgram(program_blue)
gl.glBindVertexArray(vao)
gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
gl.glBindVertexArray(0)

print("[RENDER] BLUE quad drawn to screen")
pygame.display.flip()
print("[FLIP] Buffer swapped")

print("\n[INFO] Displaying for 3 seconds...")
print("!!! YOU SHOULD SEE A BLUE SCREEN !!!")
pygame.time.wait(3000)

buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
data = np.frombuffer(buffer, dtype=np.uint8).tobytes()
surface = pygame.image.fromstring(data, (width, height), 'RGB', True)
pygame.image.save(surface, "test_blue.png")
print("[SAVED] test_blue.png")

# Cleanup
print("\n[INFO] Cleaning up...")
gl.glDeleteVertexArrays(1, [vao])
gl.glDeleteBuffers(1, [vbo])
gl.glDeleteProgram(program)
gl.glDeleteProgram(program_green)
gl.glDeleteProgram(program_blue)
pygame.quit()

print("\n" + "=" * 70)
print("[SUCCESS] Simple color test completed!")
print("\nGenerated screenshots:")
print("  - test_red.png   (RED screen)")
print("  - test_green.png (GREEN screen)")
print("  - test_blue.png  (BLUE screen)")
print("\nIf these screenshots show correct colors, rendering works!")
print("If window was still black, it's a display driver issue.")
print("=" * 70)
