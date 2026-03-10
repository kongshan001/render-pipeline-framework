"""
检查截图文件的实际内容 - 使用 pygame
"""

import pygame
import os

print("=" * 70)
print("Screenshot Analysis (with pygame)")
print("=" * 70)

# 初始化 pygame（不需要显示）
pygame.init()

# 检查所有截图
screenshots = [
    "test_red.png",
    "test_green.png",
    "test_blue.png",
    "debug_1_scene.png",
    "debug_5_screen.png",
]

for filename in screenshots:
    if not os.path.exists(filename):
        print(f"\n[MISSING] {filename}")
        continue

    try:
        # 加载图片
        img = pygame.image.load(filename)

        # 获取基本信息
        width, height = img.get_width(), img.get_height()

        # 获取像素数据
        pixels = pygame.surfarray.pixels3d(img)

        # 计算平均颜色
        avg_r = int(pixels[:, :, 0].mean())
        avg_g = int(pixels[:, :, 1].mean())
        avg_b = int(pixels[:, :, 2].mean())

        # 获取中心像素
        center_x, center_y = width // 2, height // 2
        center_pixel = pixels[center_x, center_y]
        corner_pixel = pixels[0, 0]

        del pixels  # 释放锁定

        # 判断颜色
        is_black = avg_r < 10 and avg_g < 10 and avg_b < 10

        print(f"\n{filename}:")
        print(f"  Size: {width}x{height}")
        print(f"  Center pixel: RGB{center_pixel}")
        print(f"  Corner pixel: RGB{corner_pixel}")
        print(f"  Average color: RGB({avg_r}, {avg_g}, {avg_b})")

        if is_black:
            print(f"  Status: ⚠️  BLACK SCREEN (all dark)")
        elif avg_r > 200 and avg_g < 50 and avg_b < 50:
            print(f"  Status: ✅ RED SCREEN")
        elif avg_r < 50 and avg_g > 200 and avg_b < 50:
            print(f"  Status: ✅ GREEN SCREEN")
        elif avg_r < 50 and avg_g < 50 and avg_b > 200:
            print(f"  Status: ✅ BLUE SCREEN")
        else:
            print(f"  Status: ✅ MIXED COLORS")

    except Exception as e:
        print(f"\n{filename}: ERROR - {e}")

pygame.quit()

print("\n" + "=" * 70)
print("Analysis complete!")
print("\nConclusion:")
print("  - If screenshots show correct colors: Rendering works!")
print("  - If window was still black: Display driver issue!")
print("=" * 70)
