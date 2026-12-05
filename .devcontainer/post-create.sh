#!/usr/bin/env bash
set -e

if [ -n "$OPENAI_API_BASE" ]; then
  mkdir -p "$HOME/.codex"
  cat <<EOF > "$HOME/.codex/config.toml"
model = "gpt-5-codex"
model_provider = "litellm"

[model_providers.litellm]
name = "LiteLLM"
base_url = "${OPENAI_API_BASE}"
env_key = "OPENAI_API_KEY"
EOF
fi

echo "=== 1. Setup Docker Socket & SSH Known Hosts ==="
sudo chmod 666 /var/run/docker.sock 2>/dev/null || true

# Deteksi otomatis DEVPOD_WORKSPACE_ID dari mount path DevPod jika belum terset
if [ -z "DOCKER_ODOO_VERSION" ]; then
  export DOCKER_ODOO_VERSION="13.0"
fi
if [ -z "DOCKER_PYTHON_VERSION" ]; then
  export DOCKER_PYTHON_VERSION="3.7.3"
fi
# UNITTEST_IMAGE="unittest:odoo13-python373"
if [ -z "UNITTEST_IMAGE" ]; then
  export UNITTEST_IMAGE="unittest:odoo${DOCKER_ODOO_VERSION}-python${DOCKER_PYTHON_VERSION}"
fi

echo "=== Build Odoo 13 unittest image ==="
if docker build -f /workspace/.devcontainer/Dockerfile.unittest -t "$UNITTEST_IMAGE" /workspace; then
  echo "Unittest image ready: $UNITTEST_IMAGE"
else
  echo "Unittest image build failed; workspace setup continues. Build manually with: docker build -f .devcontainer/Dockerfile.unittest -t $UNITTEST_IMAGE ." >&2
fi

mkdir -p ~/.ssh
if ! grep -q "github.com" ~/.ssh/known_hosts 2>/dev/null; then
  ssh-keyscan -t ed25519 github.com >> ~/.ssh/known_hosts 2>/dev/null || true
fi

# Deteksi otomatis DEVPOD_WORKSPACE_ID dari mount path DevPod jika belum terset
if [ -z "$DEVPOD_WORKSPACE_ID" ] || [ "$DEVPOD_WORKSPACE_ID" = "odoo-dev" ]; then
  DETECTED_ID=$(docker inspect "$(hostname)" --format '{{range .Mounts}}{{if eq .Destination "/workspace"}}{{.Source}}{{end}}{{end}}' | sed -E 's|.*/workspaces/([^/]+)/content.*|\1|')
  if [ -n "$DETECTED_ID" ]; then
    export DEVPOD_WORKSPACE_ID="$DETECTED_ID"
    sed -i '/^export DEVPOD_WORKSPACE_ID=/d' ~/.bashrc 2>/dev/null || true
    echo "export DEVPOD_WORKSPACE_ID=\"$DETECTED_ID\"" >> ~/.bashrc
  fi
fi
RUNNING_DIR="/workspace/.runtime"
mkdir -p "$RUNNING_DIR"
# Buat panduan story per workspace tanpa menimpa konten Owner.
if [ ! -e "/workspace/.runtime/intent.md" ]; then
  cat <<'EOF' > /workspace/.runtime/intent.md
# Intent: [Nama Fitur atau Perubahan]
Author: [Nama / Peran]
Date: [YYYY-MM-DD]
Status: [draft | approved | dropped]

## Problem
[Jelaskan masalah pengguna saat ini dalam 1–3 kalimat. Fokus pada apa yang tidak bisa dilakukan pengguna atau hambatan yang terjadi.]

## Proposed Outcome
[Apa perubahan nyata yang ingin dicapai setelah fitur ini dirilis? Hindari menyebut solusi teknis dulu.]

## Affected Users & Systems
- **Users:** [Siapa yang terdampak]
- **Systems:** [Modul, layanan, atau alur kerja yang bersinggungan]

## Constraints
- Kompatibel dengan Odoo 13.0 Community tanpa menambah dependensi Python eksternal baru.
- Gunakan image odoo:13.0@sha256:487514270bff6f4a37cfb7532a2f513cfca7ea4ce996f628c6d9edd4502be2a6 untuk keperluan testing.
- Agent menulis document directory .runtime
- [Batasan keras: tenggat waktu, regulasi, anggaran, keamanan, atau sistem yang tidak boleh diubah]

## Out of Scope
- Pembatasan enforcement melalui RPC/ORM langsung
- [Daftar tegas hal-hal yang TIDAK akan dikerjakan pada iterasi ini]

## Open Questions
- [Hal-hal yang masih berupa asumsi atau perlu dikonfirmasi sebelum masuk ke tahap desain]
EOF
  echo "-> intent.md berhasil dibuat."
fi

echo "=== 2. Menunggu PostgreSQL Siap ==="
until pg_isready -h db -U odoo; do
  sleep 2
done

echo "=== 3. Inisialisasi Database odoo_dev (Jika Belum Ada) ==="
DB_EXISTS=$(PGPASSWORD=odoo psql -h db -U odoo -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='odoo_dev'")
if [ "$DB_EXISTS" != "1" ]; then
  echo "Membuat database odoo_dev..."
  PGPASSWORD=odoo createdb -h db -U odoo odoo_dev
fi

# Cek apakah tabel inti Odoo sudah terinisialisasi
TABLE_EXISTS=$(PGPASSWORD=odoo psql -h db -U odoo -d odoo_dev -tAc "SELECT to_regclass('public.ir_module_module')")
if [ "$TABLE_EXISTS" != "ir_module_module" ]; then
  echo "Menginisialisasi modul base pada odoo_dev..."
  PROJECT=$(docker inspect "$(hostname)" --format '{{index .Config.Labels "com.docker.compose.project"}}')
  docker exec "${PROJECT}-odoo-1" odoo -c /etc/odoo/odoo.conf -d odoo_dev -i base --without-demo=all --stop-after-init
fi

echo "=== 4. Aktivasi Hermes Skills-as-Code ==="
if [ -d "/workspace/.agents/skills" ]; then
  hermes skills trust /workspace
else
  echo "Direktori .agents/skills tidak ditemukan; lewati trust proyek."
fi

COPILOT_AGENTS=/workspace/.agents/skills
HERMES_PROFILE_AGENT=/home/${USERNAME}/.hermes/profiles

for src in "${COPILOT_AGENTS}"/*.agent.md; do
  [ -e "$src" ] || continue
  role="$(basename "$src" .agent.md)"
  dest_dir="${HERMES_PROFILE_AGENT}/${role}-agent"

  mkdir -p "$dest_dir"
  cp "$src" "${dest_dir}/SOUL.md"
done


# Generate .vscode/launch.json otomatis jika belum ada
if [ ! -f /workspace/.vscode/launch.json ]; then
  mkdir -p /workspace/.vscode
  cat <<'EOF' > /workspace/.vscode/launch.json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Attach Odoo 13 (Docker)",
      "type": "debugpy",
      "request": "attach",
      "connect": {
        "host": "odoo",
        "port": 5678
      },
      "pathMappings": [
        {
          "localRoot": "${workspaceFolder}",
          "remoteRoot": "/workspace"
        }
      ],
      "justMyCode": false
    }
  ]
}
EOF
  echo "-> .vscode/launch.json berhasil dibuat."
fi

chmod +x /workspace/.devcontainer/odoo-ctl.sh 2>/dev/null || true
sudo ln -sf /workspace/.devcontainer/odoo-ctl.sh /usr/local/bin/odoo-ctl

echo "=== 5. Inisialisasi Graphify & Knowledge Graph ==="
cd /workspace


# Daftarkan skill Graphify ke Hermes Agent
graphify hermes install || graphify agents install || true

if [ -d "/workspace/.git" ]; then
 # Abaikan folder graphify-out secara lokal tanpa mengubah .gitignore repo
 mkdir -p /workspace/.git/info
 grep -qxF "graphify-out/" /workspace/.git/info/exclude 2>/dev/null || echo "graphify-out/" >> /workspace/.git/info/exclude

 # Bangun knowledge graph awal hanya jika belum ada
 if [ ! -f "/workspace/graphify-out/graph.json" ]; then
   echo "Membangun initial knowledge graph (0-token AST mode)..."
   graphify /workspace --no-llm || true
 else
   echo "Knowledge graph sudah tersedia di /workspace/graphify-out/graph.json"
 fi

 # Pasang post-commit hook agar graph update inkremental setiap commit
 graphify hook install 2>/dev/null || true
fi

echo "=== Workspace Siap! ==="
echo "URL Live Demo: https://${DEVPOD_WORKSPACE_ID}.dev.agusramdan.web.id"
