"""
纹理采样诊断 - 检查 prefilter 是否正确读取了 scene 纹理
"""

import sys
sys.path.insert(0, '.')

import pygame
import OpenGL.GL as gl
import numpy as np
import ctypes

print("=" * 70)
print("Texture Sampling Diagnostic")
print("=" * 70)

pygame.init()
width, height = 800, 600
pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
gl.glViewport(0, 0, width, height)

print(f"\n[OK] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")

# ============================================================================
# 步骤 1: 渲染场景到纹理
# ============================================================================

print("\n[步骤 1] 渲染场景到纹理...")

# 创建场景着色器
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
    FragColor = vec4(1.0, 0.5, 0.2, 1.0);  // Orange color
}
"""

vs = gl.glCreateShader(gl.GL_VERTEX_SHADER)
gl.glShaderSource(vs, VS_SCENE)
gl.glCompileShader(vs)

fs = gl.glCreateShader(gl.GL_FRAGMENT_SHADER)
gl.glShaderSource(fs, FS_SCENE)
gl.glCompileShader(fs)

program_scene = gl.glCreateProgram()
gl.glAttachShader(program_scene, vs)
gl.glAttachShader(program_scene, fs)
gl.glLinkProgram(program_scene)

print(f"[OK] Scene shader: {program_scene}")

# 创建场景纹理和 FBO
scene_tex = gl.glGenTextures(1)
gl.glBindTexture(gl.GL_TEXTURE_2D, scene_tex)
gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, width, height, 0,
                gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

scene_fbo = gl.glGenFramebuffers(1)
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, scene_fbo)
gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0,
                          gl.GL_TEXTURE_2D, scene_tex, 0)
# **关键修复**：设置绘制缓冲区
gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

print(f"[OK] Scene texture: {scene_tex}, FBO: {scene_fbo}")

# 渲染场景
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

# 渲染橙色三角形到场景纹理
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, scene_fbo)
gl.glClearColor(0.0, 0.0, 0.0, 1.0)
gl.glClear(gl.GL_COLOR_BUFFER_BIT)
gl.glUseProgram(program_scene)
gl.glBindVertexArray(vao)
gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
gl.glBindVertexArray(0)
# **关键修复**：强制完成渲染命令
gl.glFinish()

# **关键修复**：在 FBO 仍然绑定时读取像素！
buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)

# 然后才解绑 FBO
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
data = np.frombuffer(buffer, dtype=np.uint8)
surface = pygame.image.fromstring(data.tobytes(), (width, height), 'RGB', True)
pygame.image.save(surface, "diagnose_1_scene.png")
print("[SAVED] diagnose_1_scene.png")

# 分析场景像素
pixels = data.reshape((height, width, 3))
non_zero = np.count_nonzero(pixels)
max_val = np.max(pixels)
print(f"[INFO] Scene pixels: non_zero={non_zero}, max={max_val}")

# ============================================================================
# 步骤 2: 测试纹理采样（最简单的测试）
# ============================================================================

print("\n[步骤 2] 测试纹理采样...")

# 创建采样着色器（最简单：直接输出纹理）
VS_SAMPLE = """
#version 330 core
layout (location = 0) in vec2 aPos;
layout (location = 1) in vec2 aTexCoord;
out vec2 vTexCoord;
void main() {
    vTexCoord = aTexCoord;
    gl_Position = vec4(aPos, 0.0, 1.0);
}
"""

FS_SAMPLE = """
#version 330 core
in vec2 vTexCoord;
out vec4 FragColor;
uniform sampler2D uTexture;
void main() {
    vec4 color = texture(uTexture, vTexCoord);
    FragColor = color;  // 直接输出纹理内容
}
"""

vs_sample = gl.glCreateShader(gl.GL_VERTEX_SHADER)
gl.glShaderSource(vs_sample, VS_SAMPLE)
gl.glCompileShader(vs_sample)

fs_sample = gl.glCreateShader(gl.GL_FRAGMENT_SHADER)
gl.glShaderSource(fs_sample, FS_SAMPLE)
gl.glCompileShader(fs_sample)

program_sample = gl.glCreateProgram()
gl.glAttachShader(program_sample, vs_sample)
gl.glAttachShader(program_sample, fs_sample)
gl.glLinkProgram(program_sample)

print(f"[OK] Sample shader: {program_sample}")

# 创建全屏四边形（带纹理坐标）
fullscreen_vertices = np.array([
    -1.0, -1.0,  0.0, 0.0,
     1.0, -1.0,  1.0, 0.0,
    -1.0,  1.0,  0.0, 1.0,
     1.0,  1.0,  1.0, 1.0,
], dtype=np.float32)

vao_full = gl.glGenVertexArrays(1)
vbo_full = gl.glGenBuffers(1)

gl.glBindVertexArray(vao_full)
gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo_full)
gl.glBufferData(gl.GL_ARRAY_BUFFER, fullscreen_vertices.nbytes,
                 fullscreen_vertices, gl.GL_STATIC_DRAW)
gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 16, None)
gl.glEnableVertexAttribArray(0)
gl.glVertexAttribPointer(1, 2, gl.GL_FLOAT, gl.GL_FALSE, 16, ctypes.c_void_p(8))
gl.glEnableVertexAttribArray(1)
gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
gl.glBindVertexArray(0)

# 渲染到屏幕（采样场景纹理）
print("\n[测试 2.1] 渲染到屏幕（采样场景纹理）...")
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
gl.glClearColor(0.0, 0.0, 0.0, 1.0)
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

gl.glUseProgram(program_sample)

# **关键步骤**：绑定场景纹理到纹理单元 0
gl.glActiveTexture(gl.GL_TEXTURE0)
gl.glBindTexture(gl.GL_TEXTURE_2D, scene_tex)

# 设置纹理 uniform
tex_loc = gl.glGetUniformLocation(program_sample, "uTexture")
gl.glUniform1i(tex_loc, 0)

print(f"[INFO] Texture bound to unit 0, tex={scene_tex}")
print(f"[INFO] Uniform 'uTexture' location={tex_loc}")

gl.glBindVertexArray(vao_full)
gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
gl.glBindVertexArray(0)

# 读取屏幕像素
buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
data = np.frombuffer(buffer, dtype=np.uint8)
surface = pygame.image.fromstring(data.tobytes(), (width, height), 'RGB', True)
pygame.image.save(surface, "diagnose_2_sample_screen.png")
print("[SAVED] diagnose_2_sample_screen.png")

# 分析采样结果
pixels = data.reshape((height, width, 3))
non_zero = np.count_nonzero(pixels)
max_val = np.max(pixels)
avg_val = int(np.mean(pixels))

print(f"\n[结果] 屏幕采样像素:")
print(f"  非零像素: {non_zero}/{width*height} ({non_zero/(width*height)*100:.1f}%)")
print(f"  最大值: {max_val}")
print(f"  平均值: {avg_val}")

if non_zero == 0:
    print("  结论: 纹理采样完全失败！[X]")
elif max_val < 50:
    print("  结论: 纹理采样有问题，接近黑色！[!]")
else:
    print("  结论: 纹理采样正常！[OK]")

# ============================================================================
# 步骤 3: 渲染到另一个 FBO 并采样
# ============================================================================

print("\n[步骤 3] 渲染到 FBO 并采样...")

# 创建输出纹理
output_tex = gl.glGenTextures(1)
gl.glBindTexture(gl.GL_TEXTURE_2D, output_tex)
gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, width, height, 0,
                gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

output_fbo = gl.glGenFramebuffers(1)
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, output_fbo)
gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0,
                          gl.GL_TEXTURE_2D, output_tex, 0)
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

print(f"[OK] Output FBO: fbo={output_fbo}, tex={output_tex}")

# 渲染到输出 FBO（采样场景纹理）
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, output_fbo)
gl.glClearColor(0.0, 0.0, 0.0, 1.0)
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

gl.glUseProgram(program_sample)

# **再次绑定纹理**
gl.glActiveTexture(gl.GL_TEXTURE0)
gl.glBindTexture(gl.GL_TEXTURE_2D, scene_tex)
tex_loc = gl.glGetUniformLocation(program_sample, "uTexture")
gl.glUniform1i(tex_loc, 0)

gl.glBindVertexArray(vao_full)
gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
gl.glBindVertexArray(0)

gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

# 读取输出 FBO
buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
data = np.frombuffer(buffer, dtype=np.uint8)
surface = pygame.image.fromstring(data.tobytes(), (width, height), 'RGB', True)
pygame.image.save(surface, "diagnose_3_sample_fbo.png")
print("[SAVED] diagnose_3_sample_fbo.png")

# 分析
pixels = data.reshape((height, width, 3))
non_zero = np.count_nonzero(pixels)
max_val = np.max(pixels)

print(f"\n[结果] FBO 采样像素:")
print(f"  非零像素: {non_zero}/{width*height} ({non_zero/(width*height)*100:.1f}%)")
print(f"  最大值: {max_val}")

if non_zero == 0:
    print("  结论: FBO 纹理采样完全失败！[X]")
else:
    print("  结论: FBO 纹理采样正常！[OK]")

# 清理
gl.glDeleteVertexArrays(1, [vao, vao_full])
gl.glDeleteBuffers(1, [vbo, vbo_full])
gl.glDeleteTextures(1, [scene_tex, output_tex])
gl.glDeleteFramebuffers(1, [scene_fbo, output_fbo])
gl.glDeleteProgram(program_scene)
gl.glDeleteProgram(program_sample)
pygame.quit()

print("\n" + "=" * 70)
print("诊断完成！")
print()
print("生成的文件:")
print("  1. diagnose_1_scene.png      - 原始场景（橙色三角形）")
print("  2. diagnose_2_sample_screen.png - 采样到屏幕")
print("  3. diagnose_3_sample_fbo.png    - 采样到 FBO")
print()
print("如果文件 2 和 3 都是黑色，")
print("说明纹理采样有问题，这就是 prefilter 全黑的原因！")
print("=" * 70)
