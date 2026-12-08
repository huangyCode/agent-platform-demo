"""生成多模态演示用的模拟零件图（PNG + PDF）。数据全部虚构。
用法：python gen_drawings.py <输出目录>   需要 Pillow 和 PyMuPDF。"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
FONT = "/System/Library/Fonts/STHeiti Medium.ttc"
if not Path(FONT).exists():
    FONT = "/System/Library/Fonts/PingFang.ttc"

PARTS = [
    dict(file="drawing_flange_FL-200.png", title="法兰盘", no="FL-200-03", material="Q235", od=200, id_=80,
         thick=20, holes="8×Φ18 均布 PCD160", tol="±0.1", surface="热镀锌", qty=500, weight="4.1kg"),
    dict(file="drawing_shaft_SH-45.png", title="传动轴", no="SH-45-01", material="45#钢 调质 HB220-250", od=45, id_=0,
         thick=320, holes="键槽 14×5.5×60", tol="h7", surface="发黑", qty=1200, weight="3.9kg"),
]


def font(size):
    return ImageFont.truetype(FONT, size)


def draw_part(p):
    W, H = 1600, 1100
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, W - 20, H - 20], outline="black", width=4)
    cx, cy = 560, 470
    if p["title"] == "法兰盘":
        R, r = 300, 120
        d.ellipse([cx - R, cy - R, cx + R, cy + R], outline="black", width=4)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline="black", width=4)
        import math
        for k in range(8):
            a = k * math.pi / 4
            hx, hy = cx + 240 * math.cos(a), cy + 240 * math.sin(a)
            d.ellipse([hx - 27, hy - 27, hx + 27, hy + 27], outline="black", width=3)
        d.line([cx - R, cy + R + 40, cx + R, cy + R + 40], fill="black", width=2)
        d.text((cx - 40, cy + R + 48), f"Φ{p['od']}", font=font(32), fill="black")
        d.text((cx - 30, cy - 20), f"Φ{p['id_']}", font=font(30), fill="black")
        d.text((cx + 40, cy - R - 50), p["holes"], font=font(26), fill="black")
        # 侧视图（剖面）：厚度标注在这里
        sx = cx + R + 90
        d.rectangle([sx, cy - R, sx + 60, cy + R], outline="black", width=4)
        d.rectangle([sx, cy - r, sx + 60, cy + r], fill="white", outline="black", width=2)
        d.line([sx, cy + R + 40, sx + 60, cy + R + 40], fill="black", width=2)
        d.text((sx + 8, cy + R + 48), f"{p['thick']}", font=font(32), fill="black")
        d.text((sx - 10, cy - R - 50), "A-A", font=font(26), fill="black")
    else:
        d.rectangle([140, cy - 70, 1000, cy + 70], outline="black", width=4)
        d.rectangle([400, cy - 70, 620, cy - 40], outline="black", width=3)
        d.line([140, cy + 120, 1000, cy + 120], fill="black", width=2)
        d.text((520, cy + 128), f"{p['thick']}", font=font(32), fill="black")
        d.text((1020, cy - 20), f"Φ{p['od']} {p['tol']}", font=font(32), fill="black")
        d.text((420, cy - 120), p["holes"], font=font(26), fill="black")
    # 标题栏
    x0, y0 = 1080, 640
    d.rectangle([x0, y0, W - 40, H - 40], outline="black", width=3)
    rows = [("零件名称", p["title"]), ("图号", p["no"]), ("材料", p["material"]),
            ("数量", f"{p['qty']} 件"), ("表面处理", p["surface"]), ("未注公差", p["tol"]),
            ("单重", p["weight"])]
    rh = (H - 40 - y0) / len(rows)
    for i, (k, v) in enumerate(rows):
        y = y0 + i * rh
        d.line([x0, y, W - 40, y], fill="black", width=2)
        d.text((x0 + 12, y + 10), k, font=font(28), fill="black")
        d.text((x0 + 170, y + 10), v, font=font(28), fill="black")
    d.line([x0 + 160, y0, x0 + 160, H - 40], fill="black", width=2)
    d.text((40, 40), "技术要求：1. 去毛刺锐边  2. 未注倒角 C1", font=font(28), fill="black")
    img.save(OUT / p["file"])
    return OUT / p["file"]


if __name__ == "__main__":
    import fitz
    pngs = [draw_part(p) for p in PARTS]
    # 第一张图另存一份 PDF（模拟客户发来的 PDF 图纸：页面只有图、没有文字层）
    doc = fitz.open()
    for png in pngs[:1]:
        page = doc.new_page(width=1600 * 0.6, height=1100 * 0.6)
        page.insert_image(page.rect, filename=str(png))
    doc.save(OUT / "drawing_flange_FL-200.pdf")
    print("ok", [p.name for p in pngs])
