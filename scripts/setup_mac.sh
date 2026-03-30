#!/usr/bin/env bash
set -euo pipefail

# ---------------------------------------------------------------------------
# Vox — macOS Setup
# ---------------------------------------------------------------------------

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV_DIR="$PROJECT_DIR/.venv"
DATA_DIR="$HOME/.local/share/vox"
VOSK_MODEL="vosk-model-small-en-us-0.15"
VOSK_URL="https://alphacephei.com/vosk/models/${VOSK_MODEL}.zip"
LOG_FILE="$HOME/Library/Logs/vox.log"
LAUNCH_AGENTS="$HOME/Library/LaunchAgents"
PLIST_DST="$LAUNCH_AGENTS/com.vox.plist"

info()  { echo -e "\033[1;34m[*]\033[0m $*"; }
ok()    { echo -e "\033[1;32m[✓]\033[0m $*"; }
warn()  { echo -e "\033[1;33m[!]\033[0m $*"; }
err()   { echo -e "\033[1;31m[!]\033[0m $*"; }

# ---------------------------------------------------------------------------
# 1. System dependencies
# ---------------------------------------------------------------------------
info "Checking system dependencies..."

if ! command -v brew >/dev/null; then
    err "Homebrew not found. Install it from https://brew.sh"
    exit 1
fi

if ! command -v python3 >/dev/null; then
    err "python3 not found — run: brew install python"
    exit 1
fi

if ! brew list portaudio &>/dev/null; then
    info "Installing PortAudio..."
    brew install portaudio
fi

ok "System dependencies OK"

# ---------------------------------------------------------------------------
# 2. Virtual environment & Python dependencies
# ---------------------------------------------------------------------------
if [ ! -d "$VENV_DIR" ]; then
    info "Creating virtual environment..."
    python3 -m venv "$VENV_DIR"
fi

info "Installing Python dependencies (including mlx-whisper)..."
"$VENV_DIR/bin/pip" install --upgrade pip -q
"$VENV_DIR/bin/pip" install -r "$PROJECT_DIR/requirements/requirements-macos.txt"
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
# 5. Pre-download MLX Whisper model weights
# HF_HUB_DISABLE_XET=1 prevents hf-xet from calling external tools that
# trigger the xcode-select shim on macOS without Xcode CLT installed.
# Metal kernel compilation happens on first app launch, not here.
# ---------------------------------------------------------------------------
info "Pre-downloading MLX Whisper medium model weights (this may take a while)..."
HF_HUB_DISABLE_XET=1 "$VENV_DIR/bin/python" -c "
from huggingface_hub import snapshot_download
print('Downloading model weights from HuggingFace...')
snapshot_download('mlx-community/whisper-medium-mlx')
print('Weights downloaded.')
" && ok "MLX Whisper model weights cached" || {
    warn "Model pre-download skipped (will download on first app launch)"
}

# ---------------------------------------------------------------------------
# 6. LaunchAgent (autostart)
# ---------------------------------------------------------------------------
info "Installing LaunchAgent..."
mkdir -p "$LAUNCH_AGENTS"
mkdir -p "$(dirname "$LOG_FILE")"

sed \
    -e "s|PLACEHOLDER_VENV_PYTHON|$VENV_DIR/bin/python|g" \
    -e "s|PLACEHOLDER_MAIN_PY|$PROJECT_DIR/main.py|g" \
    -e "s|PLACEHOLDER_LOG|$LOG_FILE|g" \
    "$PROJECT_DIR/service/com.vox.plist" > "$PLIST_DST"

launchctl unload "$PLIST_DST" 2>/dev/null || true
ok "LaunchAgent installed at $PLIST_DST"

# ---------------------------------------------------------------------------
# 7. Microphone permission reminder
# ---------------------------------------------------------------------------
echo ""
warn "macOS microphone access:"
echo "    On first run macOS will request microphone permission."
echo "    If denied: System Settings → Privacy & Security → Microphone"
echo "    and enable your terminal app."
echo ""

echo ""
info "Setup complete!"
echo ""
echo "    # Test manually:"
echo "    $VENV_DIR/bin/python $PROJECT_DIR/main.py"
echo ""
echo "    # Enable autostart:"
echo "    launchctl load $PLIST_DST"
echo ""
echo "    # Disable autostart:"
echo "    launchctl unload $PLIST_DST"
echo ""
echo "    # View logs:"
echo "    tail -f $LOG_FILE"
echo ""
