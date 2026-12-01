#!/usr/bin/env bash
# Päivittää demon PythonAnywhereen: hakee uusimman koodin GitHubista ja lataa sovelluksen uudelleen.
# Aja PythonAnywheren Bash-konsolissa:  bash deploy_pythonanywhere.sh
set -euo pipefail

# WSGI-tiedoston polku näkyy PythonAnywheren Web-välilehdellä.
WSGI_FILE="/var/www/taifjalo_pythonanywhere_com_wsgi.py"

cd "$(dirname "$0")"
git pull --ff-only
echo "Versio: $(git log -1 --format='%h %s')"

if [ ! -f "$WSGI_FILE" ]; then
  echo "WSGI-tiedostoa ei löydy: $WSGI_FILE"
  echo "Tarkista polku Web-välilehdeltä ja korjaa se tämän skriptin alkuun."
  exit 1
fi

# WSGI-tiedoston koskeminen käynnistää sovelluksen uudelleen muutamassa sekunnissa.
touch "$WSGI_FILE"
echo "Valmis. Jos muutit static/-kansion tiedostoja, paina lisäksi Web-välilehden Reload-painiketta."
