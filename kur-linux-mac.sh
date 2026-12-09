#!/usr/bin/env bash
# Sayrin PrintX - Linux / macOS installer:  ./kur-linux-mac.sh   then  ./baslat.sh
set -e
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "python3 not found - install Python 3.10+ first"; exit 1; }
[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip >/dev/null
.venv/bin/python -m pip install -r requirements.txt
cat > baslat.sh <<'EOS'
#!/usr/bin/env bash
cd "$(dirname "$0")"
exec .venv/bin/python -m printx "$@"
EOS
chmod +x baslat.sh
echo "Done. Start with:  ./baslat.sh"
