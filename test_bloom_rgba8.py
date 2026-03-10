"""
Bloom Debug - 使用 GL_RGBA8 格式
使用标准的 8 位纹理格式，而不是浮点格式
"""

import sys
sys.path.insert(0, '.')

import pygame
import OpenGL.GL as gl
import numpy as np
import ctypes

# ============================================================================
# Shaders (same as before)
# ============================================================================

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

FS_BLOOM_PREFILTER = """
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

FS_BLOOM_BLUR = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform sampler2D uTexture;
uniform vec2 uDirection;
uniform float uSpread;
uniform float uIntensity;
void main() {
    vec2 texelSize = 1.0 / vec2(800, 600);
    vec3 result = vec3(0.0);

    for(int i = -2; i <= 2; i++) {
        float weight = exp(-0.5 * float(i * i) / (uSpread * uSpread));
        vec2 offset = uDirection * texelSize * float(i);
        result += texture(uTexture, vTexCoord + offset).rgb * weight;
    }

    FragColor = vec4(result * uIntensity, 1.0);
}
"""

FS_COMBINE = """
#version 330 core
out vec4 FragColor;
in vec2 vTexCoord;
uniform sampler2D uSceneTexture;
uniform sampler2D uBloomTexture;
uniform float uBloomIntensity;
void main() {
    vec3 scene = texture(uSceneTexture, vTexCoord).rgb;
    vec3 bloom = texture(uBloomTexture, vTexCoord).rgb;

    FragColor = vec4(scene + bloom * uBloomIntensity, 1.0);
}
"""

# ============================================================================
# Shader Compilation
# ============================================================================

def compile_shader(source, shader_type):
    shader = gl.glCreateShader(shader_type)
    gl.glShaderSource(shader, source)
    gl.glCompileShader(shader)

    status = gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS)
    if not status:
        log = gl.glGetShaderInfoLog(shader)
        print(f"[ERROR] Shader compile failed:\n{log.decode()}")
        return None
    return shader

def create_program(vs_source, fs_source):
    vs = compile_shader(vs_source, gl.GL_VERTEX_SHADER)
    fs = compile_shader(fs_source, gl.GL_FRAGMENT_SHADER)

    if not vs or not fs:
        return None

    program = gl.glCreateProgram()
    gl.glAttachShader(program, vs)
    gl.glAttachShader(program, fs)
    gl.glLinkProgram(program)

    status = gl.glGetProgramiv(program, gl.GL_LINK_STATUS)
    if not status:
        log = gl.glGetProgramInfoLog(program)
        print(f"[ERROR] Program link failed:\n{log.decode()}")
        return None

    return program

# ============================================================================
# Fullscreen Triangle
# ============================================================================

fullscreen_vertices = np.array([
    -1.0, -1.0,         0.0, 0.0,
     1.0, -1.0,         1.0, 0.0,
    -1.0,  1.0,         0.0, 1.0,
     1.0,  1.0,         1.0, 1.0,
], dtype=np.float32)

def create_fullscreen_vao():
    vao = gl.glGenVertexArrays(1)
    vbo = gl.glGenBuffers(1)

    gl.glBindVertexArray(vao)
    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
    gl.glBufferData(gl.GL_ARRAY_BUFFER, fullscreen_vertices.nbytes,
                     fullscreen_vertices, gl.GL_STATIC_DRAW)

    # **关键修复**：stride 应该是 16（2 floats + 2 floats = 16 bytes）
    gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 16, None)
    gl.glEnableVertexAttribArray(0)

    gl.glVertexAttribPointer(1, 2, gl.GL_FLOAT, gl.GL_FALSE, 16, ctypes.c_void_p(8))
    gl.glEnableVertexAttribArray(1)

    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
    gl.glBindVertexArray(0)

    return vao

# ============================================================================
# Texture/FBO Creation - USING GL_RGBA8
# ============================================================================

def create_texture(width, height):
    tex_id = gl.glGenTextures(1)
    gl.glBindTexture(gl.GL_TEXTURE_2D, tex_id)

    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)

    # ✅ 使用标准的 8 位 RGBA 格式
    gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, width, height, 0,
                    gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)

    gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
    return tex_id

def create_fbo(texture_id):
    fbo = gl.glGenFramebuffers(1)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0,
                              gl.GL_TEXTURE_2D, texture_id, 0)

    status = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
    if status != gl.GL_FRAMEBUFFER_COMPLETE:
        print(f"[ERROR] FBO incomplete: {status}")
        return None

    # **关键修复**：设置绘制缓冲区
    gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
    return fbo

# ============================================================================
# Save Texture from FBO
# ============================================================================

def save_fbo_texture(fbo, texture_id, filename, width, height):
    """Read texture from FBO and save to file"""
    # **修复**：保存当前 FBO 状态
    current_fbo = gl.glGetIntegerv(gl.GL_DRAW_FRAMEBUFFER_BINDING)

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)

    gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
    buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
    data = np.frombuffer(buffer, dtype=np.uint8)

    # **添加**：像素统计
    pixels = data.reshape((height, width, 3))
    non_zero = np.count_nonzero(pixels)
    max_val = np.max(pixels)
    avg_val = int(np.mean(pixels))
    print(f"  [STATS] {filename}: non_zero={non_zero}/{width*height} ({non_zero/(width*height)*100:.1f}%), max={max_val}, avg={avg_val}")

    data = data.tobytes()
    surface = pygame.image.fromstring(data, (width, height), 'RGB', True)
    pygame.image.save(surface, filename)
    print(f"[SAVED] {filename}")

    # **修复**：恢复之前的 FBO 状态
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, current_fbo)

# ============================================================================
# Main
# ============================================================================

def main():
    print("=" * 70)
    print("Bloom Debug - RGBA8 Format Version")
    print("=" * 70)
    print("\nKEY CHANGE:")
    print("  Using GL_RGBA8 instead of GL_RGBA16F")
    print("  This should work better with Intel HD Graphics 4400")
    print("=" * 70)

    pygame.init()
    width, height = 800, 600
    pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("Bloom Debug - RGBA8")

    gl.glViewport(0, 0, width, height)

    print(f"\n[OK] Window: {width}x{height}")
    print(f"[OK] OpenGL: {gl.glGetString(gl.GL_VERSION).decode()}")

    # Create fullscreen VAO
    print("\n[1/4] Creating fullscreen geometry...")
    fullscreen_vao = create_fullscreen_vao()
    print(f"[OK] VAO: {fullscreen_vao}")

    # Create shaders
    print("\n[2/4] Creating shaders...")
    scene_program = create_program(VS_FULLSCREEN, FS_SCENE)
    prefilter_program = create_program(VS_FULLSCREEN, FS_BLOOM_PREFILTER)
    blur_program = create_program(VS_FULLSCREEN, FS_BLOOM_BLUR)
    combine_program = create_program(VS_FULLSCREEN, FS_COMBINE)
    print(f"[OK] Shaders created")

    # Create textures and FBOs
    print("\n[3/4] Creating textures and FBOs (GL_RGBA8)...")

    scene_tex = create_texture(width, height)
    scene_fbo = create_fbo(scene_tex)
    print(f"[OK] Scene: tex={scene_tex}, fbo={scene_fbo}")

    bloom_tex = create_texture(width // 4, height // 4)
    bloom_fbo = create_fbo(bloom_tex)
    print(f"[OK] Bloom: tex={bloom_tex}, fbo={bloom_fbo}")

    temp_tex = create_texture(width // 4, height // 4)
    temp_fbo = create_fbo(temp_tex)
    print(f"[OK] Temp: tex={temp_tex}, fbo={temp_fbo}")

    # ============================================================================
    # STAGE 1: Render Scene
    # ============================================================================
    print("\n" + "=" * 70)
    print("STAGE 1: Rendering scene")
    print("=" * 70)

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, scene_fbo)
    gl.glClearColor(0.0, 0.0, 0.0, 1.0)
    gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    gl.glUseProgram(scene_program)
    color_loc = gl.glGetUniformLocation(scene_program, "uColor")
    gl.glUniform3f(color_loc, 1.0, 1.0, 1.0)  # 使用与 quarter-res 测试相同的值

    gl.glBindVertexArray(fullscreen_vao)
    gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
    gl.glBindVertexArray(0)

    # **关键修复**：强制完成渲染命令
    gl.glFinish()

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    print("\n[INFO] Saving STAGE 1 result...")
    save_fbo_texture(scene_fbo, scene_tex, "debug_rgba8_1_scene.png", width, height)

    # ============================================================================
    # STAGE 2: Prefilter
    # ============================================================================
    print("\n" + "=" * 70)
    print("STAGE 2: Extracting bright pixels (threshold = 0.2)")
    print("=" * 70)

    # **关键修复**：设置 viewport 到 bloom 纹理的大小（1/4 分辨率）
    gl.glViewport(0, 0, width // 4, height // 4)

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, bloom_fbo)
    gl.glClearColor(0.0, 0.0, 0.0, 1.0)
    gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    gl.glUseProgram(prefilter_program)

    gl.glActiveTexture(gl.GL_TEXTURE0)
    gl.glBindTexture(gl.GL_TEXTURE_2D, scene_tex)
    tex_loc = gl.glGetUniformLocation(prefilter_program, "uTexture")
    gl.glUniform1i(tex_loc, 0)

    threshold_loc = gl.glGetUniformLocation(prefilter_program, "uThreshold")
    gl.glUniform1f(threshold_loc, 0.01)  # **超低阈值**以捕获更多亮度

    gl.glBindVertexArray(fullscreen_vao)
    gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
    gl.glBindVertexArray(0)

    # **关键修复**：强制完成渲染命令
    gl.glFinish()

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    print("\n[INFO] Saving STAGE 2 result...")
    save_fbo_texture(bloom_fbo, bloom_tex, "debug_rgba8_2_prefilter.png", width // 4, height // 4)

    # ============================================================================
    # STAGE 3-5: Blur and Combine
    # ============================================================================
    print("\n[STAGE 3-5] Blur and Combine...")

    # STAGE 3
    gl.glViewport(0, 0, width // 4, height // 4)  # **关键修复**：1/4 分辨率
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, temp_fbo)
    gl.glClearColor(0.0, 0.0, 0.0, 1.0)
    gl.glClear(gl.GL_COLOR_BUFFER_BIT)
    gl.glUseProgram(blur_program)
    gl.glActiveTexture(gl.GL_TEXTURE0)
    gl.glBindTexture(gl.GL_TEXTURE_2D, bloom_tex)
    gl.glUniform1i(gl.glGetUniformLocation(blur_program, "uTexture"), 0)
    gl.glUniform2f(gl.glGetUniformLocation(blur_program, "uDirection"), 1.0, 0.0)
    gl.glUniform1f(gl.glGetUniformLocation(blur_program, "uSpread"), 0.7)
    gl.glUniform1f(gl.glGetUniformLocation(blur_program, "uIntensity"), 1.5)
    gl.glBindVertexArray(fullscreen_vao)
    gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
    gl.glBindVertexArray(0)

    # **关键修复**：强制完成渲染命令
    gl.glFinish()

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
    save_fbo_texture(temp_fbo, temp_tex, "debug_rgba8_3_blur_h.png", width // 4, height // 4)

    # STAGE 4
    gl.glViewport(0, 0, width // 4, height // 4)  # **关键修复**：1/4 分辨率
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, bloom_fbo)
    gl.glClearColor(0.0, 0.0, 0.0, 1.0)
    gl.glClear(gl.GL_COLOR_BUFFER_BIT)
    gl.glUseProgram(blur_program)
    gl.glActiveTexture(gl.GL_TEXTURE0)
    gl.glBindTexture(gl.GL_TEXTURE_2D, temp_tex)
    gl.glUniform1i(gl.glGetUniformLocation(blur_program, "uTexture"), 0)
    gl.glUniform2f(gl.glGetUniformLocation(blur_program, "uDirection"), 0.0, 1.0)
    gl.glUniform1f(gl.glGetUniformLocation(blur_program, "uSpread"), 0.7)
    gl.glUniform1f(gl.glGetUniformLocation(blur_program, "uIntensity"), 1.5)
    gl.glBindVertexArray(fullscreen_vao)
    gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
    gl.glBindVertexArray(0)

    # **关键修复**：强制完成渲染命令
    gl.glFinish()

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
    save_fbo_texture(bloom_fbo, bloom_tex, "debug_rgba8_4_blur_v.png", width // 4, height // 4)

    # STAGE 5
    gl.glViewport(0, 0, width, height)  # **关键修复**：恢复全分辨率
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
    gl.glClearColor(0.0, 0.0, 0.0, 1.0)
    gl.glClear(gl.GL_COLOR_BUFFER_BIT)
    gl.glUseProgram(combine_program)
    gl.glActiveTexture(gl.GL_TEXTURE0)
    gl.glBindTexture(gl.GL_TEXTURE_2D, scene_tex)
    gl.glUniform1i(gl.glGetUniformLocation(combine_program, "uSceneTexture"), 0)
    gl.glActiveTexture(gl.GL_TEXTURE1)
    gl.glBindTexture(gl.GL_TEXTURE_2D, bloom_tex)
    gl.glUniform1i(gl.glGetUniformLocation(combine_program, "uBloomTexture"), 1)
    gl.glUniform1f(gl.glGetUniformLocation(combine_program, "uBloomIntensity"), 1.5)
    gl.glBindVertexArray(fullscreen_vao)
    gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
    gl.glBindVertexArray(0)

    # **关键修复**：强制完成渲染命令
    gl.glFinish()

    buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
    data = np.frombuffer(buffer, dtype=np.uint8).tobytes()
    surface = pygame.image.fromstring(data, (width, height), 'RGB', True)
    pygame.image.save(surface, "debug_rgba8_5_screen.png")
    print("[SAVED] debug_rgba8_5_screen.png")

    # Display
    print("\n[INFO] Displaying for 3 seconds...")
    pygame.display.flip()
    pygame.time.wait(3000)

    # Cleanup
    print("\n[INFO] Cleaning up...")
    gl.glDeleteVertexArrays(1, [fullscreen_vao])
    gl.glDeleteTextures(1, [scene_tex, bloom_tex, temp_tex])
    gl.glDeleteFramebuffers(1, [scene_fbo, bloom_fbo, temp_fbo])
    gl.glDeleteProgram(scene_program)
    gl.glDeleteProgram(prefilter_program)
    gl.glDeleteProgram(blur_program)
    gl.glDeleteProgram(combine_program)
    pygame.quit()

    print("\n" + "=" * 70)
    print("[SUCCESS] RGBA8 version complete!")
    print("\nUsing GL_RGBA8 should fix the FBO rendering issue.")
    print("Check debug_rgba8_2_prefilter.png - it should NOT be black now!")
    print("=" * 70)

if __name__ == "__main__":
    main()
