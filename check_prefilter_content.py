"""
检查 Prefilter 截图的实际像素内容
验证是否有任何非零像素
"""

import pygame
import os

print("=" * 70)
print("Prefilter 截图像素分析")
print("=" * 70)

# 检查原始版本和修复版本
files = {
    "debug_2_prefilter.png": "原始版本 (阈值 0.5)",
    "debug_fixed_2_prefilter.png": "修复版本 (阈值 0.15)"
}

for filename, description in files.items():
    if not os.path.exists(filename):
        print(f"\n{filename}: 文件不存在")
        continue

    print(f"\n{'=' * 70}")
    print(f"{filename}")
    print(f"说明: {description}")
    print('=' * 70)

    try:
        # 加载图片
        img = pygame.image.load(filename)
        width, height = img.get_width(), img.get_height()

        print(f"尺寸: {width}x{height}")

        # 获取像素数据
        pixels = pygame.surfarray.pixels3d(img)

        # 统计非零像素
        non_zero_count = 0
        max_r = max_g = max_b = 0
        total_r = total_g = total_b = 0

        for y in range(height):
            for x in range(width):
                r, g, b = pixels[x, y]

                if r > 0 or g > 0 or b > 0:
                    non_zero_count += 1

                if r > max_r: max_r = r
                if g > max_g: max_g = g
                if b > max_b: max_b = b

                total_r += r
                total_g += g
                total_b += b

        del pixels  # 释放锁定

        total_pixels = width * height
        avg_r = total_r // total_pixels
        avg_g = total_g // total_pixels
        avg_b = total_b // total_pixels

        print(f"\n像素统计:")
        print(f"  总像素数: {total_pixels}")
        print(f"  非零像素: {non_zero_count} ({non_zero_count/total_pixels*100:.2f}%)")

        print(f"\n最大值:")
        print(f"  R: {max_r}, G: {max_g}, B: {max_b}")

        print(f"\n平均值:")
        print(f"  R: {avg_r}, G: {avg_g}, B: {avg_b}")

        # 判断状态
        if non_zero_count == 0:
            print(f"\n状态: ❌ 完全全黑（没有任何非零像素）")
        elif non_zero_count < 10:
            print(f"\n状态: ⚠️  几乎全黑（只有 {non_zero_count} 个非零像素）")
        elif non_zero_count < 100:
            print(f"\n状态: ⚠️  大部分是黑色（只有 {non_zero_count} 个非零像素 = {non_zero_count/total_pixels*100:.1f}%）")
        else:
            print(f"\n状态: ✅ 有内容（{non_zero_count} 个非零像素 = {non_zero_count/total_pixels*100:.1f}%）")

        # 计算平均亮度
        avg_brightness = (avg_r * 0.2126 + avg_g * 0.7152 + avg_b * 0.0722) / 255.0
        print(f"\n平均亮度: {avg_brightness:.3f}")

        if avg_brightness < 0.01:
            print("  结论: 几乎全黑 ❌")
        elif avg_brightness < 0.05:
            print("  结论: 非常暗 ⚠️ ")
        elif avg_brightness < 0.15:
            print("  结论: 暗，但有一些像素 ✅")
        else:
            print("  结论: 有明显的亮像素 ✅")

    except Exception as e:
        print(f"错误: {e}")

print("\n" + "=" * 70)
print("分析总结")
print("=" * 70)

print("\n预期结果:")
print("  原始版本 (阈值 0.5):")
print("    - 场景亮度 ~0.12")
print("    - 阈值 0.5")
print("    - 0.12 < 0.5 → 应该全黑 ❌")
print()
print("  修复版本 (阈值 0.15):")
print("    - 场景亮度应该更高")
print("    - 阈值 0.15")
print("    - 如果场景亮度 > 0.15 → 应该有像素 ✅")
print("    - 如果仍然全黑 → 场景仍然太暗 ❌")

print("\n" + "=" * 70)

pygame.quit()
