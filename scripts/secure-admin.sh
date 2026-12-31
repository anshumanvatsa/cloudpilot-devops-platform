#!/usr/bin/env bash
# Run on the server. Updates CloudPilot, sets a new admin password, signs out
# every session, and offers to remove admin rights from any other account.
set -euo pipefail

if docker info >/dev/null 2>&1; then D=(docker); else D=(sudo docker); fi
if "${D[@]}" compose version >/dev/null 2>&1; then
  C=("${D[@]}" compose)
elif [ "${D[0]}" = sudo ]; then
  C=(sudo docker-compose)
else
  C=(docker-compose)
fi

dir=${1:-$("${D[@]}" inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' cloudpilot-backend)}
cd "$dir"
echo "CloudPilot folder: $dir"

email=admin@cloudpilot.io
while :; do
  read -rsp "New admin password (12+ letters, digits or -_.!@%+=): " pw </dev/tty; echo
  if [[ ! $pw =~ ^[A-Za-z0-9_.!@%+=-]{12,72}$ ]]; then echo "Not accepted: wrong length or characters."; continue; fi
  read -rsp "Type it again: " pw2 </dev/tty; echo
  [ "$pw" = "$pw2" ] && break
  echo "They don't match."
done

# Older versions tracked the .env files, so a pull could change or delete them.
backup=$(mktemp -d "$HOME/cloudpilot-env-backup.XXXXXX")
for part in backend frontend; do
  [ -f "$part/.env" ] || continue
  cp -p "$part/.env" "$backup/$part.env"
  if git ls-files --error-unmatch "$part/.env" >/dev/null 2>&1; then git checkout -q HEAD -- "$part/.env"; fi
done
restore() {
  for part in backend frontend; do
    if [ -f "$backup/$part.env" ]; then mkdir -p "$part"; cp -p "$backup/$part.env" "$part/.env"; fi
  done
}
trap restore EXIT
git pull --ff-only origin main
restore
trap - EXIT
echo "Old settings saved in $backup"

touch backend/.env
chmod 600 backend/.env
secret=$(head -c 48 /dev/urandom | base64 | tr -d '\n/+=')
kept=$(grep -vE '^(ADMIN_EMAIL|ADMIN_PASSWORD|SECRET_KEY)=' backend/.env || true)
printf '%s\nSECRET_KEY=%s\nADMIN_EMAIL=%s\nADMIN_PASSWORD=%s\n' "$kept" "$secret" "$email" "$pw" > backend/.env

"${C[@]}" up -d --build backend frontend

echo "Waiting for the backend..."
for i in $(seq 60); do
  if curl -fs http://127.0.0.1:8000/ready >/dev/null; then break; fi
  if [ "$i" = 60 ]; then echo "The backend did not start. See: ${D[*]} logs cloudpilot-backend"; exit 1; fi
  sleep 2
done

sql() { "${D[@]}" exec cloudpilot-postgres psql -U cloudpilot -d cloudpilot -At -c "$1" </dev/null; }
others=$(sql "SELECT email || '  created ' || created_at FROM users WHERE role = 'admin' AND email <> '$email'")
if [ -n "$others" ]; then
  echo "Other accounts with admin rights:"; echo "$others"
  read -rp "Remove their admin rights? [y/N] " yes </dev/tty
  if [[ $yes =~ ^[Yy]$ ]]; then sql "UPDATE users SET role = 'user' WHERE role = 'admin' AND email <> '$email'"; fi
else
  echo "No other admin accounts."
fi
echo "Done. Sign in as $email with the new password."
