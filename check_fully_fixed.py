"""
检查 fully_fixed 版本的 prefilter 像素
看看是否真的有非零像素
"""

import pygame
import os

print("=" * 70)
print("检查 fully_fixed_2_prefilter.png 像素内容")
print("=" * 70)

filename = "fully_fixed_2_prefilter.png"

if not os.path.exists(filename):
    print(f"\n[ERROR] 文件不存在: {filename}")
else:
    try:
        img = pygame.image.load(filename)
        width, height = img.get_width(), img.get_height()

        print(f"\n文件信息:")
        print(f"  尺寸: {width}x{height}")
        print(f"  文件大小: {os.path.getsize(filename)} 字节")

        # 获取像素数据
        pixels = pygame.surfarray.pixels3d(img)

        # 统计
        total_pixels = width * height
        non_zero_count = 0
        max_r = max_g = max_b = 0

        for y in range(height):
            for x in range(width):
                r, g, b = pixels[x, y]
                if r > 0 or g > 0 or b > 0:
                    non_zero_count += 1
                if r > max_r: max_r = r
                if g > max_g: max_g = g
                if b > max_b: max_b = b

        avg_r = sum(pixels[:, :, 0].flatten()) // total_pixels
        avg_g = sum(pixels[:, :, 1].flatten()) // total_pixels
        avg_b = sum(pixels[:, :, 2].flatten()) // total_pixels

        print(f"\n像素统计:")
        print(f"  总像素: {total_pixels}")
        print(f"  非零像素: {non_zero_count} ({non_zero_count/total_pixels*100:.2f}%)")
        print(f"  最大值: R={max_r}, G={max_g}, B={max_b}")
        print(f"  平均值: R={avg_r}, G={avg_g}, B={avg_b}")

        if non_zero_count == 0:
            print(f"\n结论: 完全全黑！❌")
            print(f"\n这意味着:")
            print(f"  1. 场景 FBO 渲染失败")
            print(f"  2. 或者 Prefilter 着色器采样失败")
            print(f"  3. 或者阈值太高，所有像素都被过滤")
        elif non_zero_count < 100:
            print(f"\n结论: 几乎全黑！⚠️")
            print(f"  只有 {non_zero_count} 个像素非零")
        else:
            print(f"\n结论: 有内容！✅")
            print(f"  {non_zero_count} 个像素 ({non_zero_count/total_pixels*100:.1f}%)")

    except Exception as e:
        print(f"\n[ERROR] {e}")

pygame.quit()

print("\n" + "=" * 70)
