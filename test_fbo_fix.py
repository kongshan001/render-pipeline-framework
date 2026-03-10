"""
FBO 纹理渲染修复 - 确保场景正确渲染到纹理
问题：之前场景渲染到 FBO 是全黑的
"""

import pygame
import OpenGL.GL as gl
import numpy as np
import ctypes

print("=" * 70)
print("FBO Texture Render Fix")
print("=" * 70)

pygame.init()
width, height = 800, 600
pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
gl.glViewport(0, 0, width, height)

print(f"\n[OK] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")

# ============================================================================
# 场景着色器
# ============================================================================

VS_SCENE = """
#version 330 core
layout (location = 0) in vec2 aPos;
void main() {
    gl_Position = vec4(aPos, 0.0, 1.0);
}
"""

FS_SCENE = """
#version 330 core
out vec4 FragColor;
void main() {
    FragColor = vec4(1.0, 0.5, 0.2, 1.0);  // Orange
}
"""

vs = gl.glCreateShader(gl.GL_VERTEX_SHADER)
gl.glShaderSource(vs, VS_SCENE)
gl.glCompileShader(vs)

fs = gl.glCreateShader(gl.GL_FRAGMENT_SHADER)
gl.glShaderSource(fs, FS_SCENE)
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

# ============================================================================
# 创建纹理和 FBO - 修复版
# ============================================================================

print("\n[步骤 1] 创建纹理...")
tex = gl.glGenTextures(1)
gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)  # 改为 NEAREST
gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST)
gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, width, height, 0,
                gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
print(f"[OK] Texture: {tex}")

print("\n[步骤 2] 创建并绑定 FBO...")
fbo = gl.glGenFramebuffers(1)

# **关键修复**：先绑定 FBO，然后附加纹理
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0,
                          gl.GL_TEXTURE_2D, tex, 0)

# 检查 FBO 状态
status = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
print(f"FBO status: {status} (COMPLETE={gl.GL_FRAMEBUFFER_COMPLETE})")

if status != gl.GL_FRAMEBUFFER_COMPLETE:
    print("[ERROR] FBO not complete!")
    print(f"  Status code: {status}")
else:
    print("[OK] FBO complete!")

# **关键修复**：设置绘制缓冲区
gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)

print("\n[步骤 3] 渲染到 FBO...")

# **关键修复**：确保 FBO 保持绑定状态
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)

# 清除
gl.glClearColor(1.0, 0.0, 0.0, 1.0)  # 红色清除，便于验证
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

# 渲染橙色三角形
gl.glUseProgram(program)
gl.glBindVertexArray(vao)
gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
gl.glBindVertexArray(0)

# **关键修复**：强制 OpenGL 完成命令
gl.glFinish()

print("[INFO] Rendering complete")

# 读取 FBO 像素
print("\n[步骤 4] 读取 FBO 像素...")
gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
data = np.frombuffer(buffer, dtype=np.uint8)

print(f"[OK] Read {data.shape[0]} bytes")

# 分析
pixels = data.reshape((height, width, 3))
non_zero = np.count_nonzero(pixels)
max_val = np.max(pixels)
avg_val = int(np.mean(pixels))

print(f"\n像素统计:")
print(f"  非零像素: {non_zero}/{width*height} ({non_zero/(width*height)*100:.1f}%)")
print(f"  最大值: {max_val}")
print(f"  平均值: {avg_val}")

# 检查是否真的是橙色
center_pixel = pixels[height//2, width//2]
print(f"\n中心像素 RGB: {center_pixel}")

if non_zero == 0:
    print("\n结论: FBO 渲染失败！❌")
elif max_val == 0:
    print("\n结论: FBO 渲染失败！❌")
else:
    print("\n结论: FBO 渲染成功！✅")

# 保存
surface = pygame.image.fromstring(data.tobytes(), (width, height), 'RGB', True)
pygame.image.save(surface, "fix_test_fbo_render.png")
print(f"[SAVED] fix_test_fbo_render.png")

# 清理
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)  # **关键修复**：解绑 FBO
gl.glDeleteVertexArrays(1, [vao])
gl.glDeleteBuffers(1, [vbo])
gl.glDeleteTextures(1, [tex])
gl.glDeleteFramebuffers(1, [fbo])
gl.glDeleteProgram(program)
pygame.quit()

print("\n" + "=" * 70)
print("测试完成！")
print("\n如果 fix_test_fbo_render.png 显示橙色三角形，")
print("说明 FBO 渲染修复成功！")
print("=" * 70)
