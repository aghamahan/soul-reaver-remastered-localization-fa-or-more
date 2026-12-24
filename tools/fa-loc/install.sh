#!/bin/bash
# Reproducible install of the Persian game-localization toolchain.
# Safe to re-run: downloads resume, clones skip if present.
# Run as root on Ubuntu 24.04. Everything durable lives under ~/workspace/tools.
set -e
TOOLS="$HOME/workspace/tools"
mkdir -p "$TOOLS/downloads" "$TOOLS/fa-loc" "$TOOLS/soul-reaver"
export DEBIAN_FRONTEND=noninteractive

# --- apt (lean sources: full update through the proxy is very slow) ---
if [ ! -f /tmp/ubuntu.sources.bak ]; then
  cp /etc/apt/sources.list.d/ubuntu.sources /tmp/ubuntu.sources.bak || true
fi
cat > /etc/apt/sources.list.d/ubuntu.sources <<'EOF'
Types: deb
URIs: http://azure.archive.ubuntu.com/ubuntu
Suites: noble noble-updates noble-security
Components: main universe
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
EOF
apt-get update -o Acquire::Languages=none -o Acquire::http::Timeout=20 -o Acquire::Retries=1
apt-get install -y imagemagick tesseract-ocr tesseract-ocr-fas qemu-user-static
# JDK 25 and Blender come as tarballs: apt through the proxy is ~150 KB/s,
# the tarball mirrors are ~50x faster, and both stay under ~/workspace/tools.

# --- Python venv: shaping, OpenCV, BC7 decode ---
if [ ! -x "$TOOLS/fa-loc/venv/bin/python" ]; then
  python3 -m venv "$TOOLS/fa-loc/venv"
fi
"$TOOLS/fa-loc/venv/bin/pip" install --upgrade pip
"$TOOLS/fa-loc/venv/bin/pip" install uharfbuzz arabic-reshaper python-bidi \
  opencv-python-headless texture2ddecoder pillow numpy fonttools

dl() { curl -L -C - --retry 10 --retry-all-errors --retry-delay 5 -o "$TOOLS/downloads/$1" "$2"; }

# --- Ghidra 12.2 (needs JDK 25) ---
if [ ! -d "$TOOLS/ghidra_12.2_PUBLIC" ]; then
  dl ghidra_12.2_PUBLIC_20261016.zip \
    https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.2_build/ghidra_12.2_PUBLIC_20261016.zip
  echo "2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67  $TOOLS/downloads/ghidra_12.2_PUBLIC_20261016.zip" | sha256sum -c -
  (cd "$TOOLS" && unzip -q downloads/ghidra_12.2_PUBLIC_20261016.zip)
fi

# --- QuickBMS (official 32-bit Linux build; run via qemu-i386-static,
#     the VM sandbox kills native 32-bit syscalls) ---
if [ ! -x "$TOOLS/quickbms/quickbms" ]; then
  dl quickbms_linux.zip https://aluigi.altervista.org/papers/quickbms_linux.zip
  mkdir -p "$TOOLS/quickbms"
  (cd "$TOOLS/quickbms" && unzip -o -q "$TOOLS/downloads/quickbms_linux.zip")
  chmod +x "$TOOLS/quickbms/quickbms"*
fi
if [ ! -d "$TOOLS/quickbms-src/src" ]; then
  dl quickbms-src-0.12.0.zip https://aluigi.altervista.org/papers/quickbms-src-0.12.0.zip
  mkdir -p "$TOOLS/quickbms-src"
  (cd "$TOOLS/quickbms-src" && unzip -o -q "$TOOLS/downloads/quickbms-src-0.12.0.zip")
fi

# --- bc7enc_rdo (BC7 encoder, built from source) ---
if [ ! -x "$TOOLS/bc7enc_rdo/build/bc7enc" ]; then
  [ -d "$TOOLS/bc7enc_rdo" ] || git clone --depth 1 https://github.com/richgel999/bc7enc_rdo.git "$TOOLS/bc7enc_rdo"
  # upstream misses <cstdint> with gcc 13
  grep -q cstdint "$TOOLS/bc7enc_rdo/ert.h" || sed -i 's/#include <string>/#include <string>\n#include <cstdint>/' "$TOOLS/bc7enc_rdo/ert.h"
  cmake -S "$TOOLS/bc7enc_rdo" -B "$TOOLS/bc7enc_rdo/build" -DCMAKE_BUILD_TYPE=Release
  cmake --build "$TOOLS/bc7enc_rdo/build" -j4
fi

# --- Temurin JDK 25 (Ghidra 12.2 requirement) ---
if [ ! -d "$TOOLS/jdk-25.0.5.1+2" ]; then
  dl temurin-jdk25.tar.gz "https://api.adoptium.net/v3/binary/latest/25/ga/linux/x64/jdk/hotspot/normal/eclipse"
  (cd "$TOOLS" && tar xzf downloads/temurin-jdk25.tar.gz)
fi
export JAVA_HOME="$TOOLS/jdk-25.0.5.1+2"

# --- Blender 4.5.17 LTS (download.blender.org blocks this VM; use mirror) ---
if [ ! -d "$TOOLS/blender-4.5.17-linux-x64" ]; then
  dl blender-4.5.17-linux-x64.tar.xz \
    https://ftp.halifax.rwth-aachen.de/blender/release/Blender4.5/blender-4.5.17-linux-x64.tar.xz
  (cd "$TOOLS" && tar xJf downloads/blender-4.5.17-linux-x64.tar.xz)
fi

# --- Soul Reaver tools ---
[ -d "$TOOLS/soul-reaver/io_scene_xrm" ] || \
  git clone --depth 1 https://github.com/Dodylectable/io_scene_xrm.git "$TOOLS/soul-reaver/io_scene_xrm"
[ -d "$TOOLS/soul-reaver/soul-spiral-source" ] || \
  git clone --depth 1 https://github.com/TheSerioliOfNosgoth/SoulSpiral-Official.git "$TOOLS/soul-reaver/soul-spiral-source"
if [ ! -f "$TOOLS/soul-reaver/soul-spiral/SoulSpiral.exe" ]; then
  dl SoulSpiral-1.18.zip https://thelostworlds.net/Downloads/SoulSpiral-1.18.zip
  dl SoulSpiral-1.18-Source.zip https://thelostworlds.net/Downloads/SoulSpiral-1.18-Source.zip
  mkdir -p "$TOOLS/soul-reaver/soul-spiral" "$TOOLS/soul-reaver/soul-spiral-source-1.18"
  (cd "$TOOLS/soul-reaver/soul-spiral" && unzip -o -q "$TOOLS/downloads/SoulSpiral-1.18.zip")
  (cd "$TOOLS/soul-reaver/soul-spiral-source-1.18" && unzip -o -q "$TOOLS/downloads/SoulSpiral-1.18-Source.zip")
fi

# Blender addon: symlink io_scene_xrm into Blender 4.5 user addons
mkdir -p "$HOME/.config/blender/4.5/scripts/addons"
ln -sfn "$TOOLS/soul-reaver/io_scene_xrm" "$HOME/.config/blender/4.5/scripts/addons/io_scene_xrm"

echo "DONE. Tests: $TOOLS/fa-loc/venv/bin/python $TOOLS/fa-loc/test_tools.py"

# --- Reverse/patch tools (2026-12-23) ---
"$TOOLS/fa-loc/venv/bin/pip" install unicorn keystone-engine capstone lief PyICU
if [ ! -x "$TOOLS/msdf-atlas-gen/build/bin/msdf-atlas-gen" ]; then
  [ -d "$TOOLS/msdf-atlas-gen" ] || git clone --depth 1 --recursive https://github.com/Chlumsky/msdf-atlas-gen.git "$TOOLS/msdf-atlas-gen"
  cmake -S "$TOOLS/msdf-atlas-gen" -B "$TOOLS/msdf-atlas-gen/build" -DCMAKE_BUILD_TYPE=Release -DMSDF_ATLAS_USE_VCPKG=OFF -DMSDF_ATLAS_USE_SKIA=OFF
  cmake --build "$TOOLS/msdf-atlas-gen/build" -j4
fi
