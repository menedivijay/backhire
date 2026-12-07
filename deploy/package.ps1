# Run on your Windows PC to bundle the backend for upload to the server.
#   powershell -ExecutionPolicy Bypass -File deploy\package.ps1
# Creates hire-backend.tgz next to this project (without venv, .env, uploads).
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$out = Join-Path (Split-Path -Parent $root) "hire-backend.tgz"

tar -czf $out `
  --exclude=venv --exclude=.env --exclude=uploads --exclude=backups `
  --exclude=__pycache__ --exclude="*.pyc" `
  app deploy Dockerfile docker-compose.yml Caddyfile requirements.txt .dockerignore .env.production.example

Write-Host "Created $out"
