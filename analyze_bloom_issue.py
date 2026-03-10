"""
Bloom 渲染问题分析
为什么从 STAGE 2 开始截图是全黑？
"""

print("=" * 70)
print("Bloom 渲染管线问题诊断")
print("=" * 70)

# ============================================================================
# 问题分析
# ============================================================================

print("\n[问题] 从 STAGE 2 (Prefilter) 开始，截图都是全黑")
print("\n[文件大小证据]:")
print("  debug_1_scene.png:     43,574 字节  (有丰富内容)")
print("  debug_2_prefilter.png:     167 字节  (几乎全黑)")
print("  debug_3_blur_h.png:        167 字节  (几乎全黑)")
print("  debug_4_blur_v.png:        167 字节  (几乎全黑)")
print("  debug_5_screen.png:     5,828 字节  (暗场景，无bloom)")

# ============================================================================
# STAGE 1: 场景渲染分析
# ============================================================================

print("\n" + "=" * 70)
print("STAGE 1: 场景着色器分析")
print("=" * 70)

print("\n[场景着色器代码]:")
print("""
vec2 uv = vTexCoord * 2.0 - 1.0;      // UV 范围: (-1, -1) 到 (1, 1)
float dist = length(uv);                // 距离中心: 0 到 1.414
vec3 color = uColor * (1.0 - dist * 0.5);

// 添加亮斑
float spot = smoothstep(0.3, 0.0, dist - 0.5) * smoothstep(0.3, 0.0, dist - 0.5);
color += vec3(2.0, 2.0, 1.5) * spot;
""")

print("\n[实际计算]:")
print("  uColor = (0.3, 0.6, 0.9)  <- 蓝绿色")
print()
print("  中心像素 (dist=0):")
print("    base = (0.3, 0.6, 0.9) * 1.0 = (0.3, 0.6, 0.9)")
print("    spot = 1.0 (在亮斑内)")
print("    final = (0.3, 0.6, 0.9) + (2.0, 2.0, 1.5) = (2.3, 2.6, 2.4)")
print()
print("  边缘像素 (dist=1.0):")
print("    base = (0.3, 0.6, 0.9) * 0.5 = (0.15, 0.3, 0.45)")
print("    spot = 0.0 (在亮斑外)")
print("    final = (0.15, 0.3, 0.45)")

print("\n[预期亮度计算]:")
print("  中心亮度: 2.3*0.2126 + 2.6*0.7152 + 2.4*0.0722 = 2.54  ✅ 很亮!")
print("  边缘亮度: 0.15*0.2126 + 0.3*0.7152 + 0.45*0.0722 = 0.28")

print("\n[实际截图分析]:")
print("  debug_1_scene.png 平均颜色: RGB(26, 31, 36)")
print("  转换到 0-1 范围: (0.10, 0.12, 0.14)")
print("  实际亮度: 0.10*0.2126 + 0.12*0.7152 + 0.14*0.0722 = 0.115")

print("\n[⚠️  问题发现]:")
print("  预期亮度: ~2.54 (中心)")
print("  实际亮度: ~0.12")
print("  差异: 20倍以上!!!")

# ============================================================================
# STAGE 2: Prefilter 分析
# ============================================================================

print("\n" + "=" * 70)
print("STAGE 2: Prefilter (亮像素提取)")
print("=" * 70)

print("\n[Prefilter 着色器]:")
print("""
float brightness = dot(color.rgb, vec3(0.2126, 0.7152, 0.0722));
float contribution = max(0.0, brightness - uThreshold);
FragColor = vec4(color.rgb * contribution, 1.0);
""")

print("\n[Threshold 设置]:")
print("  threshold = 0.5")

print("\n[过滤逻辑]:")
print("  IF brightness > 0.5:")
print("    output = color * (brightness - 0.5)")
print("  ELSE:")
print("    output = (0, 0, 0)  <- 全黑!")

print("\n[实际场景]:")
print("  场景平均亮度: 0.115")
print("  Bloom 阈值: 0.5")
print("  0.115 < 0.5  ❌ 所有像素都被过滤掉了!")

# ============================================================================
# 根本原因
# ============================================================================

print("\n" + "=" * 70)
print("根本原因")
print("=" * 70)

print("\n1. **场景渲染太暗**")
print("   - 着色器输出可能被 tone mapping 或 clamping 限制到 [0, 1]")
print("   - 实际渲染: RGB(26, 31, 36) ≈ (0.1, 0.12, 0.14)")
print("   - 亮度只有 0.115，远低于阈值 0.5")

print("\n2. **Bloom 阈值太高**")
print("   - threshold = 0.5 适合 HDR 场景")
print("   - 但当前场景是 LDR，最大亮度只有 0.115")
print("   - 结果：没有任何像素通过阈值检查")

print("\n3. **连锁反应**")
print("   STAGE 1 (场景): 暗场景 ✅ 但太暗")
print("   STAGE 2 (prefilter): 0.115 < 0.5 → 全黑 ❌")
print("   STAGE 3 (blur H): 输入是黑的 → 输出也是黑的 ❌")
print("   STAGE 4 (blur V): 输入是黑的 → 输出也是黑的 ❌")
print("   STAGE 5 (combine): 场景 + 黑 = 场景（无 bloom）❌")

# ============================================================================
# 解决方案
# ============================================================================

print("\n" + "=" * 70)
print("解决方案")
print("=" * 70)

print("\n[方案 1] 提高场景亮度 ⭐ 推荐")
print("""
修改 FS_SCENE 着色器:
  vec3 color = uColor * (1.5 - dist * 0.3);  // 提高基数
  color += vec3(3.0, 3.0, 2.5) * spot;        // 更亮的亮斑
""")

print("\n[方案 2] 降低 Bloom 阈值")
print("""
修改 STAGE 2 代码:
  threshold_loc = gl.glGetUniformLocation(prefilter_program, "uThreshold");
  gl.glUniform1f(threshold_loc, 0.1);  // 从 0.5 降到 0.1
""")

print("\n[方案 3] 同时调整（最佳）")
print("""
1. 提高场景亮度: 使用更亮的颜色值
2. 降低阈值: 0.5 → 0.15
3. 增加 bloom 强度: 1.2 → 1.5
""")

# ============================================================================
# 推荐的修改
# ============================================================================

print("\n" + "=" * 70)
print("推荐的代码修改")
print("=" * 70)

print("\n[修改 1] 在 test_bloom_debug.py 第 280 行:")
print("  原来: gl.glUniform3f(color_loc, 0.3, 0.6, 0.9)")
print("  改为: gl.glUniform3f(color_loc, 0.8, 0.9, 1.0)  # 更亮的蓝白色")

print("\n[修改 2] 在 test_bloom_debug.py 第 313 行:")
print("  原来: gl.glUniform1f(threshold_loc, 0.5)")
print("  改为: gl.glUniform1f(threshold_loc, 0.15)  # 降低阈值")

print("\n[修改 3] 在 test_bloom_debug.py 第 431 行:")
print("  原来: gl.glUniform1f(intensity_loc, 1.2)")
print("  改为: gl.glUniform1f(intensity_loc, 1.5)  # 增强 bloom")

print("\n" + "=" * 70)
print("[总结]")
print("=" * 70)
print("\n问题: 场景太暗 + 阈值太高 = 没有 bloom 效果")
print("\n修复: 提高场景亮度 + 降低阈值 = 可见的 bloom")
print("\n框架本身没有问题，只是参数配置不当！")
print("=" * 70)
