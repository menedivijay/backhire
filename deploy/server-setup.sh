#!/usr/bin/env bash
# One-time setup for a fresh Oracle Cloud Ubuntu server.
#   Usage (on the server):  bash deploy/server-setup.sh <duckdns-subdomain> <duckdns-token>
#   Example:                bash deploy/server-setup.sh hireapp 1234abcd-....
set -euo pipefail

SUBDOMAIN="${1:-}"
TOKEN="${2:-}"
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> Updating Ubuntu"
sudo apt-get update -y
sudo DEBIAN_FRONTEND=noninteractive apt-get upgrade -y
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y curl ca-certificates iptables-persistent cron

echo "==> Installing Docker (official installer)"
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
fi
sudo usermod -aG docker "$USER"
sudo systemctl enable --now docker

echo "==> Opening ports 80 and 443 in the server firewall"
# Oracle's Ubuntu images block everything except SSH by default.
for rule in "tcp 80" "tcp 443" "udp 443"; do
  set -- $rule
  if ! sudo iptables -C INPUT -p "$1" --dport "$2" -m state --state NEW -j ACCEPT 2>/dev/null; then
    sudo iptables -I INPUT 6 -p "$1" --dport "$2" -m state --state NEW -j ACCEPT
  fi
done
sudo netfilter-persistent save

if [[ -n "$SUBDOMAIN" && -n "$TOKEN" ]]; then
  echo "==> Keeping ${SUBDOMAIN}.duckdns.org pointed at this server (every 5 minutes)"
  mkdir -p "$HOME/duckdns"
  cat > "$HOME/duckdns/duck.sh" <<EOF
#!/usr/bin/env bash
curl -fsS "https://www.duckdns.org/update?domains=${SUBDOMAIN}&token=${TOKEN}&ip=" -o "$HOME/duckdns/duck.log"
EOF
  chmod 700 "$HOME/duckdns/duck.sh"
  "$HOME/duckdns/duck.sh" && echo "DuckDNS: $(cat "$HOME/duckdns/duck.log")"
  ( crontab -l 2>/dev/null | grep -v duckdns/duck.sh; echo "*/5 * * * * $HOME/duckdns/duck.sh >/dev/null 2>&1" ) | crontab -
fi

echo "==> Scheduling nightly backups at 02:30"
chmod +x "$APP_DIR"/deploy/*.sh
( crontab -l 2>/dev/null | grep -v deploy/backup.sh; echo "30 2 * * * cd $APP_DIR && ./deploy/backup.sh >> $APP_DIR/backups/backup.log 2>&1" ) | crontab -
mkdir -p "$APP_DIR/backups"

echo
echo "Setup done. Log out and back in (so Docker works without sudo), then:"
echo "  cd $APP_DIR && cp .env.production.example .env && nano .env"
echo "  docker compose up -d --build"
