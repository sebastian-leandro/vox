#!/usr/bin/env bash
set -euo pipefail

# ---------------------------------------------------------------------------
# Vox — Linux Setup
# ---------------------------------------------------------------------------

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV_DIR="$PROJECT_DIR/.venv"
DATA_DIR="$HOME/.local/share/vox"
VOSK_MODEL="vosk-model-small-en-us-0.15"
VOSK_URL="https://alphacephei.com/vosk/models/${VOSK_MODEL}.zip"

info()  { echo -e "\033[1;34m[*]\033[0m $*"; }
ok()    { echo -e "\033[1;32m[✓]\033[0m $*"; }
err()   { echo -e "\033[1;31m[!]\033[0m $*"; }

# ---------------------------------------------------------------------------
# 1. System dependencies
# ---------------------------------------------------------------------------
info "Checking system dependencies..."

MISSING=()
command -v python3  >/dev/null || MISSING+=(python3)
command -v ydotool  >/dev/null || MISSING+=(ydotool)

if [ ${#MISSING[@]} -gt 0 ]; then
    err "Missing packages: ${MISSING[*]}"
    echo "    Install them with your package manager, e.g.:"
    echo "      sudo pacman -S ${MISSING[*]}        # Arch"
    echo "      sudo apt install ${MISSING[*]}      # Debian/Ubuntu"
    exit 1
fi

if ! pkg-config --exists portaudio-2.0 2>/dev/null; then
    err "PortAudio not found. Install it:"
    echo "      sudo pacman -S portaudio             # Arch"
    echo "      sudo apt install libportaudio2       # Debian/Ubuntu"
    exit 1
fi

ok "System dependencies OK"

# ---------------------------------------------------------------------------
# 2. Virtual environment & Python dependencies
# ---------------------------------------------------------------------------
if [ ! -d "$VENV_DIR" ]; then
    info "Creating virtual environment..."
    python3 -m venv "$VENV_DIR"
fi

info "Installing Python dependencies..."
"$VENV_DIR/bin/pip" install --upgrade pip -q

if command -v nvidia-smi >/dev/null 2>&1; then
    info "NVIDIA GPU detected — installing CUDA requirements"
    "$VENV_DIR/bin/pip" install -r "$PROJECT_DIR/requirements/requirements-linux-cuda.txt"
else
    "$VENV_DIR/bin/pip" install -r "$PROJECT_DIR/requirements/requirements.txt"
fi
ok "Python dependencies installed"

# ---------------------------------------------------------------------------
# 3. Data directory
# ---------------------------------------------------------------------------
mkdir -p "$DATA_DIR"

# ---------------------------------------------------------------------------
# 4. Vosk model
# ---------------------------------------------------------------------------
if [ -d "$DATA_DIR/$VOSK_MODEL" ]; then
    ok "Vosk model already present"
else
    info "Downloading Vosk model ($VOSK_MODEL)..."
    TMP_ZIP=$(mktemp /tmp/vosk-XXXXXX.zip)
    curl -L -o "$TMP_ZIP" "$VOSK_URL"
    unzip -q "$TMP_ZIP" -d "$DATA_DIR"
    rm "$TMP_ZIP"
    ok "Vosk model downloaded"
fi

# ---------------------------------------------------------------------------
# 5. Pre-download faster-whisper model (~1.5GB for medium)
# ---------------------------------------------------------------------------
info "Pre-downloading Whisper medium model (this may take a while)..."
"$VENV_DIR/bin/python" -c "
from faster_whisper import WhisperModel
print('Downloading/verifying model...')
WhisperModel('medium', device='cpu', compute_type='int8')
print('Model ready.')
"
ok "Whisper model cached"

# ---------------------------------------------------------------------------
# 6. ydotool daemon check
# ---------------------------------------------------------------------------
info "Checking ydotool service..."
if systemctl --user is-active ydotool.service >/dev/null 2>&1; then
    ok "ydotool service is running"
else
    echo ""
    echo "    ydotool service is NOT running. Enable it with:"
    echo "      systemctl --user enable --now ydotool.service"
    echo "    Make sure your user is in the 'input' group:"
    echo "      sudo usermod -aG input \$USER"
    echo "    (log out and back in after adding the group)"
    echo ""
fi

# ---------------------------------------------------------------------------
# 7. systemd user service
# ---------------------------------------------------------------------------
info "Installing systemd user service..."
SERVICE_DIR="$HOME/.config/systemd/user"
PYTHON_VER=$("$VENV_DIR/bin/python" -c "import sys; print(f'python{sys.version_info.major}.{sys.version_info.minor}')")

mkdir -p "$SERVICE_DIR"

sed \
    -e "s|PLACEHOLDER_PROJECT_DIR|$PROJECT_DIR|g" \
    -e "s|PLACEHOLDER_PYTHON_VER|$PYTHON_VER|g" \
    "$PROJECT_DIR/service/vox.service" > "$SERVICE_DIR/vox.service"

systemctl --user daemon-reload
ok "Service installed"

echo ""
info "Setup complete! To start:"
echo "    # Test manually first:"
echo "    $VENV_DIR/bin/python $PROJECT_DIR/main.py"
echo ""
echo "    # Then enable autostart:"
echo "    systemctl --user enable --now vox"
echo ""
