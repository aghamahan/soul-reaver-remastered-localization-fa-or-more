#!/usr/bin/env python3
"""Real functional tests for the fa-loc toolchain. Run with venv python."""
import os, struct, sys
OUT = os.path.join(os.path.dirname(__file__), "test-output")
os.makedirs(OUT, exist_ok=True)
word = "می‌شناسم"

print("== uharfbuzz shape ==")
import uharfbuzz as hb
font_path = "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf"
if not os.path.exists(font_path):
    import glob
    cands = sorted(glob.glob("/usr/share/fonts/**/Noto*Naskh*Regular*.ttf", recursive=True)
                   + glob.glob("/usr/share/fonts/**/NotoSansArabic-Regular.ttf", recursive=True))
    font_path = cands[0]
print("font:", font_path)
blob = hb.Blob.from_file_path(font_path)
face = hb.Face(blob)
font = hb.Font(face)
buf = hb.Buffer()
buf.add_str(word)
buf.guess_segment_properties()
hb.shape(font, buf)
for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
    print(f"  glyph_id={info.codepoint} cluster={info.cluster} x_advance={pos.x_advance}")

print("== arabic-reshaper + python-bidi ==")
import arabic_reshaper
from bidi.algorithm import get_display
reshaped = arabic_reshaper.reshape(word)
print("  reshaped codepoints:", [hex(ord(c)) for c in reshaped])
print("  visual order codepoints:", [hex(ord(c)) for c in get_display(reshaped)])

print("== OpenCV ==")
import cv2, numpy as np
img = np.zeros((200, 400, 3), np.uint8)
cv2.rectangle(img, (50, 40), (350, 160), (255, 255, 255), 3)
cv2.circle(img, (200, 100), 40, (255, 255, 255), -1)
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
edges = cv2.Canny(gray, 50, 150)
contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
print(f"  cv2 {cv2.__version__} edge_pixels={int((edges>0).sum())} contours={len(contours)}")
cv2.imwrite(os.path.join(OUT, "opencv-test.png"), edges)

print("== texture2ddecoder BC7 decode (real SR1 FONT1.DDS, read-only) ==")
import texture2ddecoder
dds_path = os.path.expanduser("~/workspace/soul-reaver-translation/sr1/fonts/FONT1.DDS")
data = open(dds_path, "rb").read()
h, w = struct.unpack("<II", data[12:20])
dxgi = struct.unpack("<I", data[128:132])[0]
print(f"  DDS {w}x{h} dxgi={dxgi} (98=BC7_UNORM)")
raw = texture2ddecoder.decode_bc7(data[148:], w, h)
arr = np.frombuffer(raw, np.uint8).reshape(h, w, 4)
print(f"  decoded shape={arr.shape} alpha_nonzero={int((arr[:,:,3]>0).sum())} mean={arr.mean():.2f}")
from PIL import Image
Image.fromarray(arr[:, :, [2, 1, 0, 3]]).resize((512, 512)).save(
    os.path.join(OUT, "font1-bc7-decoded-thumb.png"))
print("  saved thumbnail to test-output/font1-bc7-decoded-thumb.png")
print("ALL PYTHON TESTS OK")
