#!/usr/bin/env python3
"""
计算图片在幻灯片中的正确显示尺寸（防止变形）

用法:
  python calc_image_dims.py <图片URL> --area-width 4.8 --area-height 5.625

原理:
  - 右侧图片区域是 portrait 方向（4.8" x 5.625"，ratio ≈ 0.85）
  - 图片通常是 landscape（ratio > 1.5）
  - 按宽度适配，垂直居中，使用 contain 模式确保不变形
"""

import argparse
import requests
from PIL import Image
from io import BytesIO


def calc_image_dims(img_url, area_w, area_h):
    """
    计算图片在指定区域内的正确显示尺寸。
    
    返回: (display_x, display_y, display_w, display_h, img_ratio, area_ratio)
    """
    r = requests.get(img_url, timeout=30)
    img = Image.open(BytesIO(r.content))
    
    img_w, img_h = img.width, img.height
    img_ratio = img_w / img_h
    area_ratio = area_w / area_h
    
    if img_ratio >= area_ratio:
        # 横图或方图：按高度适配（宽度会溢出或填满）
        display_h = area_h
        display_w = area_h * img_ratio
    else:
        # 竖图：按宽度适配（高度会溢出）
        display_w = area_w
        display_h = area_w / img_ratio
    
    # 居中偏移
    offset_x = (area_w - display_w) / 2
    offset_y = (area_h - display_h) / 2
    
    return {
        "original": f"{img_w}x{img_h}",
        "original_ratio": round(img_ratio, 4),
        "area_ratio": round(area_ratio, 4),
        "display_width": round(display_w, 3),
        "display_height": round(display_h, 3),
        "offset_x": round(offset_x, 3),
        "offset_y": round(offset_y, 3),
        "sizing_mode": "contain",
        "note": f"Image ratio {img_ratio:.2f} vs area ratio {area_ratio:.2f}: "
                f"{'landscape - fit by height' if img_ratio >= area_ratio else 'portrait - fit by width'}"
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="计算图片在幻灯片中的正确显示尺寸")
    parser.add_argument("url", help="图片URL")
    parser.add_argument("--area-width", type=float, default=4.8, help="显示区域宽度（英寸）")
    parser.add_argument("--area-height", type=float, default=5.625, help="显示区域高度（英寸）")
    
    args = parser.parse_args()
    result = calc_image_dims(args.url, args.area_width, args.area_height)
    
    print(f"原始图片: {result['original']} (ratio={result['original_ratio']})")
    print(f"显示区域: {args.area_width}\" x {args.area_height}\" (ratio={result['area_ratio']})")
    print(f"显示尺寸: {result['display_width']}\" x {result['display_height']}\"")
    print(f"居中偏移: x={result['offset_x']}\", y={result['offset_y']}\"")
    print(f"适配模式: {result['sizing_mode']}")
    print(f"说明: {result['note']}")
