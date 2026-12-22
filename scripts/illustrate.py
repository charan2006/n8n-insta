"""Rasterize Mira's original editable ink layers. Requires resvg-py and Pillow."""
from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as ET
import resvg_py
from PIL import Image

root = Path(__file__).resolve().parents[1]/"cloud"
target = root/"art"
target.mkdir(exist_ok=True)
ET.register_namespace("", "http://www.w3.org/2000/svg")
for name in ("body","head","looking","blink","smile","think","point","thumb"):
    doc = ET.parse(root/"mira.svg").getroot()
    for node in list(doc):
        if node.get("id") and node.get("id")!=name:
            doc.remove(node)
    image = resvg_py.svg_to_bytes(svg_string=ET.tostring(doc,encoding="unicode"),width=900,height=1140)
    Image.open(BytesIO(image)).resize((600,760),Image.Resampling.LANCZOS).save(target/(name+".png"), optimize=True)
