#!/usr/bin/env bash
# Remove IP Changer. Use --purge to remove configuration and history too.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_USER=""
PURGE=0
DRY_RUN=0
IS_TERMUX=0

usage() {
    cat <<'EOF'
IP Changer uninstaller

Usage:
  sudo ./uninstall.sh [options]

Options:
  --user USER   remove the installation for USER
  --purge       also delete configuration, state and logs
  --dry-run     show what would be removed
  -h, --help    show this help

The Tor package, the Tor group and torrc backups are left in place.
The managed ControlPort block is removed from torrc.
EOF
}

log() { printf '[*] %s\n' "$*"; }
warn() { printf '[!] %s\n' "$*" >&2; }
die() { printf '[x] %s\n' "$*" >&2; exit 1; }

run() {
    if [ "$DRY_RUN" -eq 1 ]; then
        printf '    would run: %s\n' "$*"
    else
        "$@"
    fi
}

remove_path() {
    local path="$1"
    if [ "$DRY_RUN" -eq 1 ] || [ -w "$(dirname "$path")" ]; then
        run rm -rf "$path"
    else
        run "${SUDO[@]}" rm -rf "$path"
    fi
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --user)
            [ "$#" -ge 2 ] || die "--user needs a value"
            TARGET_USER="$2"
            shift 2
            ;;
        --user=*)
            TARGET_USER="${1#*=}"
            shift
            ;;
        --purge)
            PURGE=1
            shift
            ;;
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            die "unknown option: $1 (try --help)"
            ;;
    esac
done

if [ -n "${TERMUX_VERSION:-}" ] || [[ "${PREFIX:-}" == *com.termux* ]]; then
    IS_TERMUX=1
fi

EUID_VALUE="$(id -u)"
CURRENT_USER="$(id -un)"
OS_NAME="$(uname -s)"
if [ -z "$TARGET_USER" ]; then
    if [ "$EUID_VALUE" -eq 0 ] && [ -n "${SUDO_USER:-}" ]; then
        TARGET_USER="$SUDO_USER"
    else
        TARGET_USER="$CURRENT_USER"
    fi
fi

if [ "$IS_TERMUX" -eq 1 ]; then
    PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
    TARGET_HOME="${HOME:?HOME is not set}"
    INSTALL_DIR="$PREFIX/share/ip-changer"
    BIN_DIR="$PREFIX/bin"
    TORRC="$PREFIX/etc/tor/torrc"
    SUDO=()
else
    if [ "$EUID_VALUE" -ne 0 ]; then
        command -v sudo >/dev/null 2>&1 || die "sudo is required when not running as root"
        SUDO=(sudo)
    else
        SUDO=()
    fi
    if [ "$TARGET_USER" = "root" ]; then
        TARGET_HOME="/root"
    else
        TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || true)"
        [ -n "$TARGET_HOME" ] || TARGET_HOME="$(eval echo "~$TARGET_USER")"
    fi
    INSTALL_DIR="/opt/ip-changer"
    BIN_DIR="/usr/local/bin"
    if [ "$OS_NAME" = "Darwin" ]; then
        BREW_PREFIX=""
        if command -v brew >/dev/null 2>&1; then
            BREW_PREFIX="$(brew --prefix 2>/dev/null || true)"
        fi
        if [ -n "$BREW_PREFIX" ]; then
            TORRC="$BREW_PREFIX/etc/tor/torrc"
        elif [ -d /opt/homebrew/etc/tor ]; then
            TORRC="/opt/homebrew/etc/tor/torrc"
        else
            TORRC="/usr/local/etc/tor/torrc"
        fi
    else
        TORRC="/etc/tor/torrc"
    fi
    if [ "$EUID_VALUE" -ne 0 ]; then
        if [ -d /opt/ip-changer ]; then
            INSTALL_DIR="/opt/ip-changer"
            BIN_DIR="/usr/local/bin"
        else
            INSTALL_DIR="$TARGET_HOME/.local/share/ip-changer"
            BIN_DIR="$TARGET_HOME/.local/bin"
        fi
    elif [ "$TARGET_USER" != "root" ] && [ ! -d "$INSTALL_DIR" ] \
        && [ -d "$TARGET_HOME/.local/share/ip-changer" ]; then
        INSTALL_DIR="$TARGET_HOME/.local/share/ip-changer"
        BIN_DIR="$TARGET_HOME/.local/bin"
    fi
fi

log "Stopping IP Changer..."
if [ "$IS_TERMUX" -eq 1 ]; then
    if command -v sv >/dev/null 2>&1; then
        run sv down ipchanger || true
    fi
    run rm -rf "$PREFIX/var/service/ipchanger"
    run rm -f "$TARGET_HOME/.termux/boot/start-ipchanger"
else
    if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
        run "${SUDO[@]}" systemctl disable --now ipchanger.service || true
        run "${SUDO[@]}" rm -f /etc/systemd/system/ipchanger.service
        run "${SUDO[@]}" systemctl daemon-reload || true
    fi
fi

log "Removing the managed torrc block..."
CONFIGURE_TOR="$SCRIPT_DIR/scripts/configure_tor.py"
[ -f "$CONFIGURE_TOR" ] || CONFIGURE_TOR="$INSTALL_DIR/scripts/configure_tor.py"
PYTHON_BIN="$(command -v python3 || command -v python || true)"
if [ -f "$TORRC" ] && [ -f "$CONFIGURE_TOR" ] && [ -n "$PYTHON_BIN" ]; then
    if [ "$IS_TERMUX" -eq 1 ]; then
        run "$PYTHON_BIN" "$CONFIGURE_TOR" "$TORRC" --remove || warn "could not update torrc"
    else
        run "${SUDO[@]}" "$PYTHON_BIN" "$CONFIGURE_TOR" "$TORRC" --remove || warn "could not update torrc"
    fi
elif [ ! -f "$CONFIGURE_TOR" ]; then
    warn "configure_tor.py not found; leaving $TORRC unchanged"
elif [ -z "$PYTHON_BIN" ]; then
    warn "python not found; leaving $TORRC unchanged"
fi

log "Removing files..."
remove_path "$BIN_DIR/ipchanger"
remove_path "$INSTALL_DIR"

if [ "$PURGE" -eq 1 ]; then
    log "Purging configuration, state and logs..."
    remove_path "${XDG_CONFIG_HOME:-$TARGET_HOME/.config}/ipchanger"
    remove_path "${XDG_STATE_HOME:-$TARGET_HOME/.local/state}/ipchanger"
fi

if [ "$IS_TERMUX" -eq 0 ] && [ "$OS_NAME" = "Linux" ] && command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
    run "${SUDO[@]}" systemctl try-restart tor.service || true
fi

log "Done."
if [ "$PURGE" -eq 0 ]; then
    log "Configuration and logs were kept; use --purge to remove them."
fi
