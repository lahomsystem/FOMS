set -euo pipefail
mkdir -p out
python -m pip install -q uv
(cd new && UV_PROJECT_ENVIRONMENT="$pythonLocation" uv sync -q --locked --inexact --compile-bytecode)
playwright install chromium --with-deps > out/browser.log 2>&1
sudo apt-get install -y -q fonts-nanum > out/fonts.log 2>&1
if [ -f need_pg ]; then
  sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y > out/pg.log 2>&1
  sudo apt-get install -y -q postgresql-17 >> out/pg.log 2>&1
  ls /usr/lib/postgresql
fi
for tree in new old; do
  [ -d "$tree" ] || continue
  if [ "$tree" = old ] && cmp -s new/package-lock.json old/package-lock.json; then cp -r new/node_modules old/node_modules
  else (cd "$tree" && npm ci --no-audit --no-fund > "../out/npm_$tree.log" 2>&1); fi
  (cd "$tree" && npm run build > "../out/build_$tree.log" 2>&1) || { tail -30 "out/build_$tree.log"; exit 1; }
done
