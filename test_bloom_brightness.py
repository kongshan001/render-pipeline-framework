"""
测试：可视化 brightness 值，找出合适的阈值
"""

import sys
sys.path.insert(0, '.')

import pygame
import OpenGL.GL as gl
import numpy as np
import ctypes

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
    vec3 color = uColor * (1.0 - dist * 0.3);
    float spot = smoothstep(0.4, 0.0, dist - 0.4);
    color += vec3(3.0, 3.0, 3.0) * spot;
    FragColor = vec4(color, 1.0);
}
"""

# 可视化 brightness 值（0-1 范围）
FS_VISUALIZE_BRIGHTNESS = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform sampler2D uTexture;
void main() {
    vec4 color = texture(uTexture, vTexCoord);
    // 计算亮度（0-1 范围）
    float brightness = dot(color.rgb, vec3(0.2126, 0.7152, 0.0722));
    // 直接输出亮度值作为灰度
    FragColor = vec4(brightness, brightness, brightness, 1.0);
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
    gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
    return fbo

def analyze_fbo(fbo, width, height, name):
    """分析 FBO 像素统计"""
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
    buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
    data = np.frombuffer(buffer, dtype=np.uint8)

    pixels = data.reshape((height, width, 3))
    non_zero = np.count_nonzero(pixels)
    max_val = np.max(pixels)
    avg_val = int(np.mean(pixels))

    print(f"\n{name} 像素分析:")
    print(f"  非零像素: {non_zero}/{width*height} ({non_zero/(width*height)*100:.1f}%)")
    print(f"  最大值: {max_val}/255")
    print(f"  平均值: {avg_val}/255")
    print(f"  最大亮度: {max_val/255:.3f}")

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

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
print("Test: Visualize Brightness Values")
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
brightness_program = create_program(VS_FULLSCREEN, FS_VISUALIZE_BRIGHTNESS)
print(f"[OK] Scene program: {scene_program}")
print(f"[OK] Brightness visualizer: {brightness_program}")

# Textures and FBOs
print("\n[2/3] Creating textures and FBOs...")
scene_tex = create_texture(width, height)
scene_fbo = create_fbo(scene_tex)
print(f"[OK] Scene: tex={scene_tex}, fbo={scene_fbo}")

brightness_tex = create_texture(width, height)
brightness_fbo = create_fbo(brightness_tex)
print(f"[OK] Brightness: tex={brightness_tex}, fbo={brightness_fbo}")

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

save_fbo_texture(scene_fbo, "test_bright_1_scene.png", width, height)
analyze_fbo(scene_fbo, width, height, "Scene")

# ============================================================================
# Stage 2: Visualize Brightness
# ============================================================================

print("\n[Stage 2] Visualizing brightness values...")
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, brightness_fbo)
gl.glClearColor(0.0, 0.0, 0.0, 1.0)
gl.glClear(gl.GL_COLOR_BUFFER_BIT)

gl.glUseProgram(brightness_program)

gl.glActiveTexture(gl.GL_TEXTURE0)
gl.glBindTexture(gl.GL_TEXTURE_2D, scene_tex)
tex_loc = gl.glGetUniformLocation(brightness_program, "uTexture")
gl.glUniform1i(tex_loc, 0)

gl.glBindVertexArray(vao)
gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
gl.glBindVertexArray(0)
gl.glFinish()
gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

save_fbo_texture(brightness_fbo, "test_bright_2_brightness.png", width, height)
analyze_fbo(brightness_fbo, width, height, "Brightness")

# Cleanup
gl.glDeleteVertexArrays(1, [vao])
gl.glDeleteBuffers(1, [vbo])
gl.glDeleteTextures(1, [scene_tex, brightness_tex])
gl.glDeleteFramebuffers(1, [scene_fbo, brightness_fbo])
gl.glDeleteProgram(scene_program)
gl.glDeleteProgram(brightness_program)
pygame.quit()

print("\n" + "=" * 70)
print("Test complete!")
print()
print("Brightness image shows the luminance values (0-1) as grayscale.")
print("Use this to determine the appropriate threshold value.")
print()
print("Threshold recommendations:")
print("  - If max brightness is ~1.0, use threshold 0.3-0.5")
print("  - If max brightness is ~0.5, use threshold 0.1-0.2")
print("  - If max brightness is ~0.2, use threshold 0.02-0.05")
print("=" * 70)
