"""
直接分析场景纹理的像素值
看看 OpenGL 实际渲染了什么
"""

import sys
sys.path.insert(0, '.')

import pygame
import OpenGL.GL as gl
import numpy as np
import ctypes

print("=" * 70)
print("Scene Texture Pixel Analysis")
print("=" * 70)

# 初始化 pygame（不需要窗口）
pygame.init()

# 创建 OpenGL 上下文（隐藏窗口）
import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
width, height = 800, 600
pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)

gl.glViewport(0, 0, width, height)

print(f"\n[OK] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")

# 创建简单着色器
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

# 创建全屏三角形
vertices = np.array([-1.0, -1.0, 1.0, -1.0, -1.0, 1.0], dtype=np.float32)
vao = gl.glGenVertexArrays(1)
vbo = gl.glGenBuffers(1)

gl.glBindVertexArray(vao)
gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes, vertices, gl.GL_STATIC_DRAW)
gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 0, None)
gl.glEnableVertexAttribArray(0)
gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
gl.glBindVertexArray(0)

# 渲染到默认帧缓冲区
gl.glClearColor(0.0, 0.0, 0.0, 1.0)
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

gl.glUseProgram(program)
gl.glBindVertexArray(vao)
gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
gl.glBindVertexArray(0)

# 读取像素
print("\n[INFO] Reading pixels from default framebuffer...")
gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
data = np.frombuffer(buffer, dtype=np.uint8)

print(f"[OK] Read {data.shape[0]} bytes ({data.shape[0] // 3} pixels)")

# 分析像素
pixels = data.reshape((height, width, 3))

# 采样几个点
samples = [
    (width // 2, height // 2, "中心"),
    (0, 0, "左上角"),
    (width - 1, 0, "右上角"),
    (0, height - 1, "左下角"),
    (width - 1, height - 1, "右下角"),
]

print("\n像素采样:")
for x, y, label in samples:
    r, g, b = pixels[y, x]
    brightness = r * 0.2126 + g * 0.7152 + b * 0.0722
    print(f"  {label} ({x}, {y}): RGB({r:3d}, {g:3d}, {b:3d}) 亮度={brightness:.1f}")

# 统计
non_zero = np.count_nonzero(pixels)
total = width * height
max_r = np.max(pixels[:, :, 0])
max_g = np.max(pixels[:, :, 1])
max_b = np.max(pixels[:, :, 2])
avg_r = int(np.mean(pixels[:, :, 0]))
avg_g = int(np.mean(pixels[:, :, 1]))
avg_b = int(np.mean(pixels[:, :, 2]))

print(f"\n统计:")
print(f"  总像素: {total}")
print(f"  非零像素: {non_zero} ({non_zero/total*100:.1f}%)")
print(f"  最大值: R={max_r}, G={max_g}, B={max_b}")
print(f"  平均值: R={avg_r}, G={avg_g}, B={avg_b}")

# 保存截图
surface = pygame.image.fromstring(data.tobytes(), (width, height), 'RGB', True)
pygame.image.save(surface, "test_render.png")
print(f"\n[SAVED] test_render.png")

# 判断
if non_zero == total and max_r > 200:
    print("\n结论: 渲染正常，像素是纯白色 ✅")
elif non_zero == 0:
    print("\n结论: 渲染完全失败，所有像素都是黑色 ❌")
else:
    print(f"\n结论: 渲染异常，只有部分像素非零 ⚠️")

# 清理
gl.glDeleteVertexArrays(1, [vao])
gl.glDeleteBuffers(1, [vbo])
gl.glDeleteProgram(program)
pygame.quit()

print("\n" + "=" * 70)
