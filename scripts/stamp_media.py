#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Appose un cachet rouge permanent (verdict) sur une vidéo ou une image, puis exporte
en MP4 H.264 (720p max) ou en JPEG. Ne jamais publier une copie sans cachet.

Exemples :
  python3 scripts/stamp_media.py brut.mp4 static/videos/mon-article.mp4 --verdict "FAUX" \
      --label "FAUX · GÉNÉRÉ PAR IA" --poster static/videos/mon-article.jpg
  python3 scripts/stamp_media.py brut.jpg static/videos/mon-article.jpg --verdict "FAUX" \
      --label "FAUX · IMAGE GÉNÉRÉE PAR IA"

--verdict : grand mot translucide au centre (FAUX, TROMPEUR)
--label   : texte du bandeau rouge en haut (par défaut = verdict)
Options : --max-height 720  --max-mb 10  --start 0 --duration N (extrait)
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FOOTER = "Vérif Haïti · verif-ayiti.github.io"


def probe(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
         "-of", "csv=p=0", str(path)], text=True).strip()
    w, h = out.split(",")[:2]
    return int(w), int(h)


def build_filter(w, h, max_h, verdict, label, tmp):
    oh = min(max_h, h)
    ow = int(round(w * oh / h / 2)) * 2
    oh = int(round(oh / 2)) * 2
    band = int(oh * 0.15)
    foot = int(oh * 0.07)
    fs_top = min(int(band * 0.62), int(ow * 0.94 / (max(len(label), 1) * 0.72)))
    fs_mid = min(int(oh * 0.24), int(ow * 0.9 / (max(len(verdict), 1) * 0.72)))
    fs_foot = max(min(int(foot * 0.55), int(ow * 0.94 / (len(FOOTER) * 0.66))), 8)
    files = {}
    for key, text in (("top", label), ("mid", verdict), ("foot", FOOTER)):
        p = Path(tmp) / f"{key}.txt"
        p.write_text(text, encoding="utf-8")
        files[key] = str(p)
    f = [
        f"scale={ow}:{oh}:flags=lanczos",
        # grand cachet translucide au centre
        f"drawtext=fontfile={FONT}:textfile={files['mid']}:fontsize={fs_mid}:fontcolor=0xE02020@0.42:"
        f"borderw=4:bordercolor=white@0.35:x=(w-text_w)/2:y=(h-text_h)/2",
        # bandeau rouge en haut
        f"drawbox=x=0:y=0:w=iw:h={band}:color=0xC4161C@0.95:t=fill",
        f"drawtext=fontfile={FONT}:textfile={files['top']}:fontsize={fs_top}:fontcolor=white:"
        f"x=(w-text_w)/2:y=({band}-text_h)/2",
        # bandeau bas
        f"drawbox=x=0:y=ih-{foot}:w=iw:h={foot}:color=0x14141C@0.88:t=fill",
        f"drawtext=fontfile={FONT}:textfile={files['foot']}:fontsize={fs_foot}:fontcolor=white:"
        f"x=(w-text_w)/2:y=h-{foot}+({foot}-text_h)/2",
    ]
    return ",".join(f), ow, oh


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--verdict", required=True)
    ap.add_argument("--label")
    ap.add_argument("--poster", help="JPEG de l'image d'aperçu (vidéo seulement)")
    ap.add_argument("--max-height", type=int, default=720)
    ap.add_argument("--max-mb", type=float, default=10.0)
    ap.add_argument("--start", type=float)
    ap.add_argument("--duration", type=float)
    a = ap.parse_args()
    label = a.label or a.verdict
    w, h = probe(a.src)
    dst = Path(a.dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    is_image = dst.suffix.lower() in (".jpg", ".jpeg", ".png")
    with tempfile.TemporaryDirectory() as tmp:
        vf, ow, oh = build_filter(w, h, a.max_height, a.verdict, label, tmp)
        trim = []
        if a.start is not None:
            trim += ["-ss", str(a.start)]
        if a.duration is not None:
            trim += ["-t", str(a.duration)]
        if is_image:
            subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", a.src, "-vf", vf, "-frames:v", "1",
                                   "-q:v", "3", str(dst)])
            print(f"{dst} {dst.stat().st_size/1e6:.2f} Mo {ow}x{oh}")
            return
        for crf in (27, 30, 33, 36):
            cmd = ["ffmpeg", "-v", "error", "-y", *trim, "-i", a.src, "-vf", vf, "-c:v", "libx264",
                   "-preset", "slow", "-crf", str(crf), "-profile:v", "main", "-pix_fmt", "yuv420p",
                   "-movflags", "+faststart", "-c:a", "aac", "-b:a", "64k", "-ac", "2", str(dst)]
            subprocess.check_call(cmd)
            mb = dst.stat().st_size / 1e6
            if mb <= a.max_mb:
                break
        print(f"{dst} {mb:.2f} Mo {ow}x{oh} crf={crf}")
        if a.poster:
            subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", str(dst), "-frames:v", "1",
                                   "-q:v", "4", a.poster])


if __name__ == "__main__":
    sys.exit(main())
