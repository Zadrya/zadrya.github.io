#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Tests scripts/check-site.py: the site passes, and each fault put into a copy
# of it is found.
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
failed=0

# fault <name> <expected message> <sed expression> <file>
fault() {
  local site="$work/$1"
  mkdir "$site"
  cp -R "$root"/{assets,es,install,privacy,support,index.html,404.html,sitemap.xml,_config.yml,scripts} "$site"
  sed -i.bak "$3" "$site/$4"
  if cmp -s "$site/$4" "$site/$4.bak"; then
    echo "FAIL $1: the fault was not put in"
    failed=1
  elif output=$(python3 "$root/scripts/check-site.py" "$site" 2>&1); then
    echo "FAIL $1: not found"
    failed=1
  elif ! grep -qF -- "$2" <<<"$output"; then
    echo "FAIL $1: another message: $output"
    failed=1
  else
    echo "ok $1"
  fi
}

python3 "$root/scripts/check-site.py"
echo "ok the site"

fault broken-link "does not exist: /instal/" 's#href="/install/"#href="/instal/"#' index.html
fault missing-picture "does not exist: /assets/shots/none.webp" 's#log-en.webp#none.webp#' index.html
fault other-host "is not an address from the root" 's#src="/assets/icon.svg"#src="https://example.com/icon.svg"#' index.html
fault unknown-link "links to an unknown host" 's#https://github.com/Zadrya/Application"#https://example.com/"#' index.html
fault wrong-download "links to an unknown download" 's#download/zadrya.apk"#download/app.apk"#' index.html
fault script "has a script" 's#</main>#<script></script></main>#' privacy/index.html
fault no-policy "does not have the content security policy" "s#default-src 'none'#default-src *#" support/index.html
fault untranslated "has another structure" 's#</ol>#<li>One more</li></ol>#' es/install/index.html
fault no-alt "has a picture without alt" 's# alt="[^"]*"##' es/index.html
fault not-in-map "does not have /privacy/" '/io\/privacy/d' sitemap.xml
fault published-script "scripts: would be published" '/- scripts/d' _config.yml

exit "$failed"
