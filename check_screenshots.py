"""
检查截图文件的实际内容
"""

from PIL import Image
import os

print("=" * 70)
print("Screenshot Analysis")
print("=" * 70)

# 检查所有截图
screenshots = [
    "test_red.png",
    "test_green.png",
    "test_blue.png",
    "debug_1_scene.png",
    "debug_2_prefilter.png",
    "debug_3_blur_h.png",
    "debug_4_blur_v.png",
    "debug_5_screen.png",
    "bloom_result.png",
]

for filename in screenshots:
    if not os.path.exists(filename):
        print(f"\n[MISSING] {filename}")
        continue

    # 打开图片
    img = Image.open(filename)

    # 获取基本信息
    width, height = img.size
    mode = img.mode
    format_img = img.format

    # 采样检查像素
    pixels = list(img.getdata())

    # 计算平均颜色
    if len(pixels) > 0:
        # 采样几个点
        center_pixel = pixels[len(pixels) // 2]
        corner_pixel = pixels[0]

        # 计算整体平均值
        avg_r = sum(p[0] for p in pixels) // len(pixels)
        avg_g = sum(p[1] for p in pixels) // len(pixels)
        avg_b = sum(p[2] for p in pixels) // len(pixels)

        # 判断是否是全黑
        is_black = avg_r < 10 and avg_g < 10 and avg_b < 10

        print(f"\n{filename}:")
        print(f"  Size: {width}x{height}")
        print(f"  Mode: {mode}, Format: {format_img}")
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
    else:
        print(f"\n{filename}: EMPTY")

print("\n" + "=" * 70)
print("Analysis complete!")
print("=" * 70)
