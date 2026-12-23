#!/usr/bin/env bash
# ==============================================================================
# Bài 02: Debian Server Initial Setup & Hardening (Debian 12 Bookworm / 13)
# Mục tiêu: Tạo user thường có quyền sudo, cấu hình UFW firewall, bảo mật SSH
#           và bật tự động cập nhật bảo mật.
# LƯU Ý: Chạy từng phần với quyền root trong lần đầu thiết lập VM,
#        KHÔNG tắt PasswordAuthentication trước khi test đăng nhập SSH key thành công!
# ==============================================================================
set -euo pipefail

NEW_USER="${1:-devops}"
SSH_PORT="${SSH_PORT:-22}"

if [[ "${EUID}" -ne 0 ]]; then
  echo "[ERROR] Vui lòng chạy script này bằng root (hoặc: su -)." >&2
  exit 1
fi

echo "=== 1. Cập nhật hệ thống & cài gói cơ bản (Debian thường thiếu sudo/curl khi cài minimal) ==="
apt-get update && apt-get upgrade -y
apt-get install -y sudo ufw curl wget git vim htop ca-certificates gnupg unattended-upgrades fail2ban

echo "=== 2. Tạo user '${NEW_USER}' và cấp quyền sudo ==="
if id "${NEW_USER}" &>/dev/null; then
  echo "[INFO] User '${NEW_USER}' đã tồn tại."
else
  adduser --gecos "" "${NEW_USER}"
  usermod -aG sudo "${NEW_USER}"
  echo "[OK] Đã tạo user '${NEW_USER}' và thêm vào nhóm sudo."
fi

echo "=== 3. Sao chép SSH authorized_keys từ root sang '${NEW_USER}' (nếu có) ==="
USER_HOME=$(eval echo "~${NEW_USER}")
mkdir -p "${USER_HOME}/.ssh"
if [[ -f /root/.ssh/authorized_keys ]]; then
  cp /root/.ssh/authorized_keys "${USER_HOME}/.ssh/authorized_keys"
  echo "[OK] Đã copy authorized_keys từ /root/.ssh/"
else
  touch "${USER_HOME}/.ssh/authorized_keys"
  echo "[WARN] Chưa có /root/.ssh/authorized_keys. Nhớ dán public key vào ${USER_HOME}/.ssh/authorized_keys!"
fi
chown -R "${NEW_USER}:${NEW_USER}" "${USER_HOME}/.ssh"
chmod 700 "${USER_HOME}/.ssh"
chmod 600 "${USER_HOME}/.ssh/authorized_keys"

echo "=== 4. Cấu hình tường lửa UFW ==="
ufw default deny incoming
ufw default allow outgoing
ufw allow "${SSH_PORT}/tcp" comment 'SSH'
ufw allow 80/tcp comment 'HTTP'
ufw allow 443/tcp comment 'HTTPS'
ufw --force enable
ufw status verbose

echo "=== 5. Tạo file drop-in hardening SSH (/etc/ssh/sshd_config.d/99-hardening.conf) ==="
cat <<EOF > /etc/ssh/sshd_config.d/99-hardening.conf
Port ${SSH_PORT}
PermitRootLogin no
PubkeyAuthentication yes
# Chỉ bật dòng dưới sau khi đã test đăng nhập bằng SSH Key cho user '${NEW_USER}' thành công:
PasswordAuthentication no
KbdInteractiveAuthentication no
X11Forwarding no
MaxAuthTries 3
EOF

echo "=== 6. Kiểm tra cú pháp sshd trước khi reload ==="
sshd -t
echo "[OK] Cấu hình SSH hợp lệ."
echo "[QUAN TRỌNG] Mở một terminal MỚI trên máy thật và chạy:"
echo "  ssh ${NEW_USER}@<IP_VM> -p ${SSH_PORT}"
echo "Nếu đăng nhập thành công KHÔNG cần mật khẩu, hãy chạy: systemctl reload ssh"
