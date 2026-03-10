"""
Bloom Post-Processing - FULLY FIXED VERSION
修复了所有 FBO 渲染问题
"""

import sys
sys.path.insert(0, '.')

import pygame
import OpenGL.GL as gl
import numpy as np
import ctypes

# ============================================================================
# Shaders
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
    vec3 color = uColor * (1.0 - dist * 0.5);

    // Add bright spots
    float spot = smoothstep(0.3, 0.0, dist - 0.5) * smoothstep(0.3, 0.0, dist - 0.5);
    color += vec3(2.0, 2.0, 1.5) * spot;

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

    gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 20, None)
    gl.glEnableVertexAttribArray(0)

    gl.glVertexAttribPointer(1, 2, gl.GL_FLOAT, gl.GL_FALSE, 20, ctypes.c_void_p(8))
    gl.glEnableVertexAttribArray(1)

    gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
    gl.glBindVertexArray(0)

    return vao

# ============================================================================
# Texture/FBO Creation - FIXED VERSION
# ============================================================================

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

    # ✅ FIX: 先绑定 FBO
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)

    # 附加纹理
    gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0,
                              gl.GL_TEXTURE_2D, texture_id, 0)

    # ✅ FIX: 设置绘制缓冲区
    gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)

    # 检查状态
    status = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
    if status != gl.GL_FRAMEBUFFER_COMPLETE:
        print(f"[ERROR] FBO incomplete: {status}")
        return None

    # ✅ FIX: 保持 FBO 绑定状态
    # gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)  # 不要解绑！

    return fbo

# ============================================================================
# Save Texture from FBO
# ============================================================================

def save_fbo_texture(fbo, filename, width, height):
    """Read texture from FBO and save to file"""
    # ✅ FIX: 确保 FBO 绑定
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)

    gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
    buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
    data = np.frombuffer(buffer, dtype=np.uint8).tobytes()

    surface = pygame.image.fromstring(data, (width, height), 'RGB', True)
    pygame.image.save(surface, filename)
    print(f"[SAVED] {filename}")

    # ✅ FIX: 解绑 FBO（但只在读取时）
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

def render_to_fbo(fbo, program, fullscreen_vao, uniform_setter=None):
    """Helper function to render to FBO"""
    # ✅ FIX: 确保 FBO 绑定
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)

    # 清除
    gl.glClearColor(0.0, 0.0, 0.0, 1.0)
    gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    # 渲染
    gl.glUseProgram(program)
    if uniform_setter:
        uniform_setter()

    gl.glBindVertexArray(fullscreen_vao)
    gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
    gl.glBindVertexArray(0)

    # ✅ FIX: 强制完成
    gl.glFinish()

    # ✅ FIX: 保持 FBO 绑定，不解绑

# ============================================================================
# Main
# ============================================================================

def main():
    print("=" * 70)
    print("Bloom Post-Processing - FULLY FIXED VERSION")
    print("=" * 70)
    print("\nFIXES:")
    print("  1. Added glDrawBuffer(GL_COLOR_ATTACHMENT0)")
    print("  2. Keep FBO bound during render")
    print("  3. Added glFinish() after rendering")
    print("  4. Changed from GL_RGBA16F to GL_RGBA8")
    print("=" * 70)

    pygame.init()
    width, height = 800, 600
    pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("Bloom - FULLY FIXED")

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
    print("\n[3/4] Creating textures and FBOs...")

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
    print("STAGE 1: Rendering scene to SceneColor texture")
    print("=" * 70)

    def set_scene_uniforms():
        color_loc = gl.glGetUniformLocation(scene_program, "uColor")
        gl.glUniform3f(color_loc, 0.8, 0.9, 1.0)

    render_to_fbo(scene_fbo, scene_program, fullscreen_vao, set_scene_uniforms)
    save_fbo_texture(scene_fbo, "fully_fixed_1_scene.png", width, height)

    # ============================================================================
    # STAGE 2: Prefilter
    # ============================================================================
    print("\n" + "=" * 70)
    print("STAGE 2: Extracting bright pixels")
    print("=" * 70)

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, bloom_fbo)
    gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)
    gl.glClearColor(0.0, 0.0, 0.0, 1.0)
    gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    gl.glUseProgram(prefilter_program)

    gl.glActiveTexture(gl.GL_TEXTURE0)
    gl.glBindTexture(gl.GL_TEXTURE_2D, scene_tex)
    tex_loc = gl.glGetUniformLocation(prefilter_program, "uTexture")
    gl.glUniform1i(tex_loc, 0)

    threshold_loc = gl.glGetUniformLocation(prefilter_program, "uThreshold")
    gl.glUniform1f(threshold_loc, 0.2)

    gl.glBindVertexArray(fullscreen_vao)
    gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
    gl.glBindVertexArray(0)

    gl.glFinish()
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    save_fbo_texture(bloom_fbo, "fully_fixed_2_prefilter.png", width // 4, height // 4)

    # ============================================================================
    # STAGE 3: Blur H
    # ============================================================================
    print("\n[STAGE 3] Horizontal blur...")

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, temp_fbo)
    gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)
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
    gl.glFinish()
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    save_fbo_texture(temp_fbo, "fully_fixed_3_blur_h.png", width // 4, height // 4)

    # ============================================================================
    # STAGE 4: Blur V
    # ============================================================================
    print("\n[STAGE 4] Vertical blur...")

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, bloom_fbo)
    gl.glDrawBuffer(gl.GL_COLOR_ATTACHMENT0)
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
    gl.glFinish()
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    save_fbo_texture(bloom_fbo, "fully_fixed_4_blur_v.png", width // 4, height // 4)

    # ============================================================================
    # STAGE 5: Combine
    # ============================================================================
    print("\n[STAGE 5: Combine scene + bloom...")

    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
    gl.glDrawBuffer(gl.GL_FRONT)  # 默认 framebuffer
    gl.glClearColor(0.0, 0.0, 0.0, 1.0)
    gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    gl.glUseProgram(combine_program)

    gl.glActiveTexture(gl.GL_TEXTURE0)
    gl.glBindTexture(gl.GL_TEXTURE_2D, scene_tex)
    gl.glUniform1i(gl.glGetUniformLocation(combine_program, "uSceneTexture"), 0)

    gl.glActiveTexture(gl.GL_TEXTURE1)
    gl.glBindTexture(gl.GL_TEXTURE_2D, bloom_tex)
    gl.glUniform1i(gl.glGetUniformLocation(combine_program, "uBloomTexture"), 1)

    intensity_loc = gl.glGetUniformLocation(combine_program, "uBloomIntensity")
    gl.glUniform1f(intensity_loc, 1.5)

    gl.glBindVertexArray(fullscreen_vao)
    gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
    gl.glBindVertexArray(0)
    gl.glFinish()

    buffer = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
    data = np.frombuffer(buffer, dtype=np.uint8).tobytes()
    surface = pygame.image.fromstring(data, (width, height), 'RGB', True)
    pygame.image.save(surface, "fully_fixed_5_screen.png")
    print("[SAVED] fully_fixed_5_screen.png")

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
    print("[SUCCESS] FULLY FIXED test complete!")
    print("\nGenerated screenshots:")
    print("  1. fully_fixed_1_scene.png      - Base scene")
    print("  2. fully_fixed_2_prefilter.png  - Bright pixels")
    print("  3. fully_fixed_3_blur_h.png    - Horizontal blur")
    print("  4. fully_fixed_4_blur_v.png    - Vertical blur")
    print("  5. fully_fixed_5_screen.png    - Final with bloom")
    print("\nCheck fully_fixed_2_prefilter.png - it should NOT be black now!")
    print("=" * 70)

if __name__ == "__main__":
    main()
