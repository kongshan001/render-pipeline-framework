"""
测试：Prefilter 不使用阈值，直接输出纹理内容
目的：验证纹理采样是否工作
"""

import sys
sys.path.insert(0, '.')

import pygame
import OpenGL.GL as gl
import numpy as np
import ctypes

# Shaders
VS_FULLSCREEN = """
#version 330 core
layout (location = 0) in vec2 aPos;
layout (location = 1) in vec2 aTexCoord;
out vec2 vTexCoord;
void main() {
    vTexCoord = aTexCoord;
    gl_Position = vec4(aPos, 0.0, 1.0);
}
"""

FS_SCENE = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform vec3 uColor;
void main() {
    vec2 uv = vTexCoord * 2.0 - 1.0;
    float dist = length(uv);

    // Simple bright gradient
    vec3 color = uColor * (1.0 - dist * 0.3);

    // Add very bright center spot
    float spot = smoothstep(0.4, 0.0, dist - 0.4);
    color += vec3(3.0, 3.0, 3.0) * spot;

    FragColor = vec4(color, 1.0);
}
"""

# **修改**：Prefilter 直接输出纹理，不做阈值过滤
FS_PREFILTER_NO_THRESHOLD = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform sampler2D uTexture;
void main() {
    // 直接输出纹理，不做任何处理
    vec4 color = texture(uTexture, vTexCoord);
    FragColor = color;
}
"""

def compile_shader(source, shader_type):
    shader = gl.glCreateShader(shader_type)
    gl.glShaderSource(shader, source)
    gl.glCompileShader(shader)
    return shader

def create_program(vs_source, fs_source):
    vs = compile_shader(vs_source, gl.GL_VERTEX_SHADER)
    fs = compile_shader(fs_source, gl.GL_FRAGMENT_SHADER)
    program = gl.glCreateProgram()
    gl.glAttachShader(program, vs)
    gl.glAttachShader(program, fs)
    gl.glLinkProgram(program)
    return program

def create_texture(width, height):
    tex_id = gl.glGenTextures(1)
    gl.glBindTexture(gl.GL_TEXTURE_2D, tex_id)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
    gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, width, height, 0,
                    gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
    gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
    return tex_id

def create_fbo(texture_id):
    fbo = gl.glGenFramebuffers(1)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0,
                              gl.GL_TEXTURE_2D, texture_id, 0)
    gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)  # 关键修复
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
    return fbo

def save_fbo_texture(fbo, filename, width, height):
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
    buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
    data = np.frombuffer(buffer, dtype=np.uint8).tobytes()
    surface = pygame.image.fromstring(data, (width, height), 'RGB', True)
    pygame.image.save(surface, filename)
    print(f"[SAVED] {filename}")
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

# ============================================================================
# Main
# ============================================================================

print("=" * 70)
print("Test: Prefilter WITHOUT threshold")
print("=" * 70)

pygame.init()
width, height = 800, 600
pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
gl.glViewport(0, 0, width, height)

print(f"\n[OK] Window: {width}x{height}")
print(f"[OK] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")

# Fullscreen VAO
fullscreen_vertices = np.array([
    -1.0, -1.0,  0.0, 0.0,
     1.0, -1.0,  1.0, 0.0,
    -1.0,  1.0,  0.0, 1.0,
     1.0,  1.0,  1.0, 1.0,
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

# Shaders
print("\n[1/3] Creating shaders...")
scene_program = create_program(VS_FULLSCREEN, FS_SCENE)
prefilter_program = create_program(VS_FULLSCREEN, FS_PREFILTER_NO_THRESHOLD)
print(f"[OK] Scene program: {scene_program}")
print(f"[OK] Prefilter program: {prefilter_program}")

# Textures and FBOs
print("\n[2/3] Creating textures and FBOs...")
scene_tex = create_texture(width, height)
scene_fbo = create_fbo(scene_tex)
print(f"[OK] Scene: tex={scene_tex}, fbo={scene_fbo}")

bloom_tex = create_texture(width // 4, height // 4)
bloom_fbo = create_fbo(bloom_tex)
print(f"[OK] Bloom: tex={bloom_tex}, fbo={bloom_fbo}")

# ============================================================================
# Stage 1: Render Scene
# ============================================================================
print("\n[3/3] Rendering...")

print("\n[Stage 1] Rendering scene to FBO...")
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, scene_fbo)
gl.glClearColor(0.0, 0.0, 0.0, 1.0)
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

gl.glUseProgram(scene_program)
color_loc = gl.glGetUniformLocation(scene_program, "uColor")
gl.glUniform3f(color_loc, 1.0, 1.0, 1.0)

gl.glBindVertexArray(vao)
gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
gl.glBindVertexArray(0)
gl.glFinish()
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

save_fbo_texture(scene_fbo, "test_nothresh_1_scene.png", width, height)

# ============================================================================
# Stage 2: Prefilter (NO THRESHOLD)
# ============================================================================

print("\n[Stage 2] Running Prefilter (NO threshold, direct texture output)...")
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, bloom_fbo)
gl.glClearColor(0.0, 0.0, 0.0, 1.0)
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

gl.glUseProgram(prefilter_program)

# Bind scene texture to unit 0
gl.glActiveTexture(gl.GL_TEXTURE0)
gl.glBindTexture(gl.GL_TEXTURE_2D, scene_tex)
tex_loc = gl.glGetUniformLocation(prefilter_program, "uTexture")
gl.glUniform1i(tex_loc, 0)

print(f"[INFO] Texture bound: tex={scene_tex}, unit=0")
print(f"[INFO] Uniform location: {tex_loc}")

gl.glBindVertexArray(vao)
gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
gl.glBindVertexArray(0)
gl.glFinish()
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

save_fbo_texture(bloom_fbo, "test_nothresh_2_prefilter.png", width // 4, height // 4)

# Cleanup
gl.glDeleteVertexArrays(1, [vao])
gl.glDeleteBuffers(1, [vbo])
gl.glDeleteTextures(1, [scene_tex, bloom_tex])
gl.glDeleteFramebuffers(1, [scene_fbo, bloom_fbo])
gl.glDeleteProgram(scene_program)
gl.glDeleteProgram(prefilter_program)
pygame.quit()

print("\n" + "=" * 70)
print("Test complete!")
print("\nGenerated files:")
print("  1. test_nothresh_1_scene.png      - Original scene")
print("  2. test_nothresh_2_prefilter.png - Prefilter output (should match scene)")
print()
print("If prefilter is still black, texture sampling is broken.")
print("If prefilter matches scene, the issue is threshold/brightness.")
print("=" * 70)
