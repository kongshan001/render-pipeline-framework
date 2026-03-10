"""
直接诊断：在 prefilter 执行后立即检查 FBO 纹理
"""

import sys
sys.path.insert(0, '.')

import pygame
import OpenGL.GL as gl
import numpy as np
import ctypes

print("=" * 70)
print("Direct FBO Diagnostic - Check Scene FBO Before Prefilter")
print("=" * 70)

pygame.init()
width, height = 800, 600
pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
gl.glViewport(0, 0, width, height)

print(f"\n[OK] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")

# 创建着色器
VS = """
#version 330 core
layout (location = 0) in vec2 aPos;
layout (location = 1) in vec2 aTexCoord;
out vec2 vTexCoord;
void main() {
    vTexCoord = aTexCoord;
    gl_Position = vec4(aPos, 0.0, 1.0);
}
"""

FS = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform vec3 uColor;
void main() {
    vec2 uv = vTexCoord * 2.0 - 1.0;
    float dist = length(uv);

    // 简单的径向渐变 + 中心亮斑
    vec3 color = uColor * (0.5 + 0.5 * (1.0 - dist));
    color += vec3(3.0, 3.0, 3.0) * smoothstep(0.4, 0.0, dist - 0.3);

    FragColor = vec4(color, 1.0);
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

# 全屏四边形
fullscreen_vertices = np.array([
    -1.0, -1.0,  0.0, 0.0,
     1.0, -1.0,  1.0, 0.0,
    -1.0,  1.0,  0.0, 1.0,
     1.0,   1.0,  1.0, 1.0,
], dtype=np.float32)

vao = gl.glGenVertexArrays(1)
vbo = gl.glGenBuffers(1)

gl.glBindVertexArray(vao)
gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
gl.glBufferData(gl.GL_ARRAY_BUFFER, fullscreen_vertices.nbytes,
                 fullscreen_vertices, gl.GL_STATIC_DRAW)

gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 16, None)
gl.glEnableVertexAttribArray(0)

gl.glVertexAttribPointer(1, 2, gl.GL_FLOAT, gl.GL_FALSE, 16, ctypes.c_void_p(8))
gl.glEnableVertexAttribArray(1)

gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
gl.glBindVertexArray(0)

# 创建场景 FBO
print("\n[步骤 1] 创建场景 FBO...")
scene_tex = gl.glGenTextures(1)
gl.glBindTexture(gl.GL_TEXTURE_2D, scene_tex)
gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST)
gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, width, height, 0,
                gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

scene_fbo = gl.glGenFramebuffers(1)
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, scene_fbo)
gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0,
                          gl.GL_TEXTURE_2D, scene_tex, 0)
gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

print(f"[OK] Scene FBO created: fbo={scene_fbo}, tex={scene_tex}")

# 渲染场景到 FBO
print("\n[步骤 2] 渲染场景到 FBO...")
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, scene_fbo)
gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)
gl.glClearColor(1.0, 0.0, 0.0, 1.0)  # 红色清除，便于验证
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

gl.glUseProgram(program)
color_loc = gl.glGetUniformLocation(program, "uColor")
gl.glUniform3f(color_loc, 1.0, 1.0, 1.0)  # 白色

gl.glBindVertexArray(vao)
gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
gl.glBindVertexArray(0)
gl.glFinish()

print("[INFO] Scene rendered to FBO")

# **关键诊断**：立即读取场景 FBO 像素
print("\n[步骤 3] 读取场景 FBO 像素...")
gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
data = np.frombuffer(buffer, dtype=np.uint8)

# 分析
pixels = data.reshape((height, width, 3))
non_zero = np.count_nonzero(pixels)
max_val = np.max(pixels)
avg_r = int(np.mean(pixels[:, :, 0]))
avg_g = int(np.mean(pixels[:, :, 1]))
avg_b = int(np.mean(pixels[:, :, 2]))

print(f"\n场景 FBO 像素统计:")
print(f"  非零像素: {non_zero}/{width*height} ({non_zero/(width*height)*100:.1f}%)")
print(f"  最大值: {max_val}")
print(f"  平均值: RGB({avg_r}, {avg_g}, {avg_b})")

if non_zero == 0:
    print("  结论: 场景 FBO 是全黑的！❌")
    print("\n这就是为什么 prefilter 全黑！")
    print("问题在于场景渲染到 FBO 这一步失败了。")
elif max_val < 50:
    print("  结论: 场景 FBO 非常暗！⚠️")
    print(f"  最大值只有 {max_val}，阈值需要低于 {max_val/255.0:.2f}")
else:
    print("  结论: 场景 FBO 有内容！✅")
    print(f"  最大值是 {max_val}，应该可以过滤出来")

# 保存场景截图
surface = pygame.image.fromstring(data.tobytes(), (width, height), 'RGB', True)
pygame.image.save(surface, "diagnose_scene_fbo.png")
print(f"\n[SAVED] diagnose_scene_fbo.png")

# 现在尝试预过滤，使用超低阈值
print("\n[步骤 4] 尝试 Prefilter（阈值 = 0.01）...")

# 创建 Prefilter 着色器
FS_PREFILTER = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform sampler2D uTexture;
uniform float uThreshold;
void main() {
    vec4 color = texture(uTexture, vTexCoord);
    float brightness = dot(color.rgb, vec3(0.2126, 0.7152, 0.0722));
    float contribution = max(0.0, brightness - uThreshold);

    FragColor = vec4(color.rgb * contribution, 1.0);
}
"""

vs_pf = gl.glCreateShader(gl.GL_VERTEX_SHADER)
gl.glShaderSource(vs_pf, VS)
gl.glCompileShader(vs_pf)

fs_pf = gl.glCreateShader(gl.GL_FRAGMENT_SHADER)
gl.glShaderSource(fs_pf, FS_PREFILTER)
gl.glCompileShader(fs_pf)

program_pf = gl.glCreateProgram()
gl.glAttachShader(program_pf, vs_pf)
gl.glAttachShader(program_pf, fs_pf)
gl.glLinkProgram(program_pf)

print(f"[OK] Prefilter shader: {program_pf}")

# 创建 Bloom FBO
bloom_tex = gl.glGenTextures(1)
gl.glBindTexture(gl.GL_TEXTURE_2D, bloom_tex)
gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST)
gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, width // 4, height // 4, 0,
                gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

bloom_fbo = gl.glGenFramebuffers(1)
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, bloom_fbo)
gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0,
                          gl.GL_TEXTURE_2D, bloom_tex, 0)
gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

print(f"[OK] Bloom FBO: fbo={bloom_fbo}, tex={bloom_tex}")

# 执行 Prefilter
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, bloom_fbo)
gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)
gl.glClearColor(0.0, 0.0, 0.0, 1.0)
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

gl.glUseProgram(program_pf)

gl.glActiveTexture(gl.GL_TEXTURE0)
gl.glBindTexture(gl.GL_TEXTURE_2D, scene_tex)
tex_loc = gl.glGetUniformLocation(program_pf, "uTexture")
gl.glUniform1i(tex_loc, 0)

threshold_loc = gl.glGetUniformLocation(program_pf, "uThreshold")
gl.glUniform1f(threshold_loc, 0.01)  # 超低阈值！

gl.glBindVertexArray(vao)
gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
gl.glBindVertexArray(0)
gl.glFinish()

print("[INFO] Prefilter executed")

# 读取 Bloom FBO 像素
print("\n[步骤 5] 读取 Bloom FBO 像素...")
buffer2 = gl.glReadPixels(0, 0, width // 4, height // 4, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
data2 = np.frombuffer(buffer2, dtype=np.uint8)

pixels2 = data2.reshape((height // 4, width // 4, 3))
non_zero2 = np.count_nonzero(pixels2)
max_val2 = np.max(pixels2)

print(f"\nPrefilter FBO 像素统计:")
print(f"  非零像素: {non_zero2}/{(width//4)*(height//4)} ({non_zero2/((width//4)*(height//4))*100:.1f}%)")
print(f"  最大值: {max_val2}")

if non_zero2 == 0:
    print("  结论: Prefilter FBO 是全黑的！❌")
    print("\n即使场景有内容，Prefilter 之后也是全黑。")
    print("说明纹理采样或阈值过滤有问题。")
else:
    print("  结论: Prefilter FBO 有内容！✅")
    print(f"  有 {non_zero2} 个像素通过过滤")

# 保存
surface2 = pygame.image.fromstring(data2.tobytes(), (width // 4, height // 4), 'RGB', True)
pygame.image.save(surface2, "diagnose_prefilter_fbo.png")
print(f"\n[SAVED] diagnose_prefilter_fbo.png")

# 清理
gl.glDeleteVertexArrays(1, [vao])
gl.glDeleteBuffers(1, [vbo])
gl.glDeleteTextures(1, [scene_tex, bloom_tex])
gl.glDeleteFramebuffers(1, [scene_fbo, bloom_fbo])
gl.glDeleteProgram(program)
gl.glDeleteProgram(program_pf)
pygame.quit()

print("\n" + "=" * 70)
print("诊断完成！")
print("\n如果场景 FBO 有内容，但 Prefilter FBO 是全黑，")
print("说明纹理采样或阈值过滤有问题。")
print("=" * 70)
