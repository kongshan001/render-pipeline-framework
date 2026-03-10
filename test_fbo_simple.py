"""
最简单的 FBO 测试 - 不使用纹理
直接渲染纯白色，验证 FBO 是否正常工作
"""

import pygame
import OpenGL.GL as gl
import numpy as np
import ctypes

print("=" * 70)
print("Simple FBO Test - No Textures")
print("=" * 70)

pygame.init()
width, height = 800, 600
pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)

gl.glViewport(0, 0, width, height)
print(f"\n[OK] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")

# 简单着色器
VS = """
#version 330 core
layout (location = 0) in vec2 aPos;
void main() {
    gl_Position = vec4(aPos, 0.0, 1.0);
}
"""

FS = """
#version 330 core
out vec4 FragColor;
void main() {
    FragColor = vec4(1.0, 1.0, 1.0, 1.0);  // Pure white
}
"""

vs = gl.glCreateShader(gl.GL_VERTEX_SHADER)
gl.glShaderSource(vs, VS)
gl.glCompileShader(vs)

fs = gl.glCreateShader(gl.GL_FRAGMENT_SHADER)
gl.glShaderSource(fs, FS)
gl.glCompileShader(fs)

program = gl.glCreateProgram()
gl.glAttachShader(program, vs)
gl.glAttachShader(program, fs)
gl.glLinkProgram(program)

print(f"[OK] Program: {program}")

# 三角形
vertices = np.array([-0.5, -0.5, 0.5, -0.5, 0.0, 0.5], dtype=np.float32)
vao = gl.glGenVertexArrays(1)
vbo = gl.glGenBuffers(1)

gl.glBindVertexArray(vao)
gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes, vertices, gl.GL_STATIC_DRAW)
gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 0, None)
gl.glEnableVertexAttribArray(0)
gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
gl.glBindVertexArray(0)

# 创建 FBO 纹理（GL_RGBA8）
print("\n[TEST 1] 创建 FBO 和纹理...")
tex = gl.glGenTextures(1)
gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, width, height, 0,
                gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

fbo = gl.glGenFramebuffers(1)
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0,
                          gl.GL_TEXTURE_2D, tex, 0)

status = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
if status == gl.GL_FRAMEBUFFER_COMPLETE:
    print(f"[OK] FBO complete: {fbo}")
else:
    print(f"[ERROR] FBO incomplete: {status}")

gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

# 渲染到 FBO
print("\n[TEST 2] 渲染纯白色三角形到 FBO...")
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
gl.glClearColor(0.0, 0.0, 0.0, 1.0)
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

gl.glUseProgram(program)
gl.glBindVertexArray(vao)
gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
gl.glBindVertexArray(0)

# 读取 FBO 内容
print("\n[TEST 3] 读取 FBO 像素...")
gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
data = np.frombuffer(buffer, dtype=np.uint8)

print(f"[OK] 读取 {data.shape[0]} 字节")

# 分析像素
pixels = data.reshape((height, width, 3))
non_zero = np.count_nonzero(pixels)
max_val = np.max(pixels)
avg_val = int(np.mean(pixels))

print(f"\n像素统计:")
print(f"  总像素: {width * height}")
print(f"  非零像素: {non_zero} ({non_zero/(width*height)*100:.1f}%)")
print(f"  最大值: {max_val}")
print(f"  平均值: {avg_val}")

if non_zero == width * height and max_val == 255:
    print(f"\n结论: FBO 渲染完全正常！✅")
elif non_zero == 0:
    print(f"\n结论: FBO 渲染完全失败！❌")
else:
    print(f"\n结论: FBO 渲染部分工作 ⚠️")

# 保存截图
surface = pygame.image.fromstring(data.tobytes(), (width, height), 'RGB', True)
pygame.image.save(surface, "test_fbo_simple.png")
print(f"\n[SAVED] test_fbo_simple.png")

# 清理
gl.glDeleteVertexArrays(1, [vao])
gl.glDeleteBuffers(1, [vbo])
gl.glDeleteTextures(1, [tex])
gl.glDeleteFramebuffers(1, [fbo])
gl.glDeleteProgram(program)
pygame.quit()

print("\n" + "=" * 70)
print("如果这个测试显示 FBO 渲染正常，")
print("那么问题出在纹理采样上，而不是 FBO 本身。")
print("=" * 70)
