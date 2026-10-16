#!/usr/bin/env bash
# Secret / private-data scanner for this Skill (run before every commit).
# Usage: secretscan.sh [DIR] ; optional PRIVATE_DENYLIST=<file with one real value per line, kept OUTSIDE the repo>
set -uo pipefail
DIR=${1:-.}; HITS=0
say(){ echo "HIT [$1] $2"; HITS=$((HITS+1)); }
files=$(find "$DIR" -type f ! -name 'secretscan.sh' ! -name '*.tar.gz' ! -name '*.sha256' ! -path '*/.git/*' ! -path '*/__pycache__/*' ! -name '*.pyc')
ALLOW_IP='^(127\.0\.0\.1|0\.0\.0\.0|1\.1\.1\.1|8\.8\.8\.8|223\.5\.5\.5|119\.29\.29\.29|198\.18\.0\.1|10\.0\.0\.0|172\.16\.0\.0|192\.168\.0\.0|100\.64\.0\.0|127\.0\.0\.0|91\.108\.[0-9]+\.0|109\.239\.140\.0|149\.154\.160\.0|192\.0\.2\.[0-9]+|198\.51\.100\.[0-9]+|203\.0\.113\.[0-9]+|198\.18\.0\.0|223\.6\.6\.6|119\.28\.28\.28|182\.254\.116\.116|114\.114\.114\.114|114\.114\.115\.115|180\.76\.76\.76|1\.2\.4\.8|210\.2\.4\.8|117\.50\.10\.10|101\.226\.4\.6|218\.30\.118\.6|123\.125\.81\.6|140\.207\.198\.6)$'
# reality-key: all-lowercase hyphenated word runs (URL slugs, 4+ words) are skipped; token: sk- must start a word (not 'risk-').
# ^ also allowed: 198.18.0.0 (fake-ip range) and well-known PUBLIC mainland DNS resolvers (AliDNS, DNSPod, 114DNS, Baidu, CNNIC, OneDNS, DNSpai) used by acceptance.py to flag CN resolvers
# Referral links that are public by design: allowed ONLY inside references/recommendations.yaml, exact strings.
ALLOW_URLS="https://jtmrhf.xn--66tw07h.com https://JTMRHF.快车.com https://lisahost.com/aff.php?aff=4959 https://app.vmiss.com/aff.php?aff=6724 https://vpn07.com/index.html#/register?code=O3v92q5T https://www.webshare.io/?referral_code=fcrebq97mq2r"
for f0 in $files; do
  f=$f0
  if [[ "$f0" == */references/recommendations.yaml ]]; then
    f=$(mktemp); awk -v list="$ALLOW_URLS" 'BEGIN{n=split(list,a," ")} {for(i=1;i<=n;i++){while((p=index($0,a[i]))>0){$0=substr($0,1,p-1) "ALLOWLISTED_URL" substr($0,p+length(a[i]))}} print}' "$f0" > "$f"
    grep -nE 'https?://' "$f" | while read -r l; do echo "HIT [non-allowlisted url in recommendations] $f0:$l"; done
  fi
  while IFS= read -r ip; do [[ "$ip" =~ $ALLOW_IP ]] || say ipv4 "$f: $ip"; done < <(grep -oE '\b([0-9]{1,3}\.){3}[0-9]{1,3}\b' "$f" | sort -u)
  grep -noE '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}' "$f" | grep -vE '00000000-0000-4000-8000-00000000000[0-9]' | while read -r l; do echo "HIT [uuid] $f:$l"; done
  grep -nE '((^|[^A-Za-z0-9])sk-(proj-)?[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_|xox[bap]-|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY)' "$f" | while read -r l; do echo "HIT [token] $f:$l"; done
  grep -noE '\b[A-Za-z0-9_-]{43}\b' "$f" | grep -vE ':A{43}$' | grep -vE ':-?[a-z0-9]+(-[a-z0-9]+){3,}-?$' | while read -r l; do echo "HIT [reality-key?] $f:$l"; done
  grep -nE '/Users/[a-z][a-z0-9_-]+' "$f" | grep -vE '/Users/(<|\$|you|USER)' | while read -r l; do echo "HIT [home-path] $f:$l"; done
  grep -nE 'https?://[^ )"]*(api/subscript|/sub/|token=)[^ )"]*' "$f" | grep -vE 'example|REPLACE|<long-random-token>|\$\{' | while read -r l; do echo "HIT [sub-url] $f:$l"; done
  grep -noE '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}' "$f" | grep -vE '@(example\.|users\.noreply)|\$\{|socks5://' | while read -r l; do echo "HIT [email] $f:$l"; done
  grep -nE '\b[0-9a-f]{32}\b' "$f" | while read -r l; do echo "HIT [hex32 id/key] $f:$l"; done
done
if [ -n "${PRIVATE_DENYLIST:-}" ] && [ -f "$PRIVATE_DENYLIST" ]; then
  while IFS= read -r v; do [ -z "$v" ] && continue; grep -rlF -- "$v" $files 2>/dev/null | while read -r f; do echo "HIT [denylist] $f (value #$(grep -nxF -- "$v" "$PRIVATE_DENYLIST" | cut -d: -f1))"; done; done < "$PRIVATE_DENYLIST"
fi
echo "---"; echo "scan done (any line starting with HIT above must be fixed)"
