#!/usr/bin/env bash
set -euo pipefail

base_sha="${1:-${BASE_SHA:-}}"
head_sha="${2:-${HEAD_SHA:-HEAD}}"

if [[ -z "${base_sha}" || "${base_sha}" =~ ^0+$ ]]; then
  if git rev-parse "${head_sha}^" >/dev/null 2>&1; then
    base_sha="$(git rev-parse "${head_sha}^")"
  else
    base_sha=""
  fi
fi

if [[ -z "${base_sha}" ]]; then
  {
    echo "ROOT_FILES="
    echo "PDF_FILES="
  } >> "${GITHUB_ENV:-/dev/null}" 2>/dev/null || true
  exit 0
fi

changed_files="$(git -c core.quotepath=false diff --name-only "${base_sha}" "${head_sha}")"

build_all="false"
if printf '%s\n' "${changed_files}" | grep -qE '^(common/)' ; then
  build_all="true"
fi

declare -A roots=()

if [[ "${build_all}" == "true" ]]; then
  while IFS= read -r f; do
    [[ -n "$f" ]] && roots["$f"]=1
  done < <(find exams -type f -name 'main.tex' -print | sort)
else
  while IFS= read -r f; do
    [[ -z "$f" ]] && continue
    [[ "$f" != exams/* ]] && continue

    dir="$(dirname "$f")"
    while [[ "$dir" != "." && "$dir" != "/" ]]; do
      if [[ -f "$dir/main.tex" ]]; then
        roots["$dir/main.tex"]=1
        break
      fi
      [[ "$dir" == "exams" ]] && break
      dir="$(dirname "$dir")"
    done
  done <<< "${changed_files}"
fi

root_files=""
for f in "${!roots[@]}"; do
  root_files+="${f}"$'\n'
done
root_files="$(printf '%s' "${root_files}" | sort)"

pdf_files="$(printf '%s\n' "${root_files}" | sed -E 's/\.tex$/.pdf/' | sed '/^$/d')"

if [[ -n "${GITHUB_ENV:-}" ]]; then
  {
    echo "ROOT_FILES<<EOF"
    printf '%s\n' "${root_files}"
    echo "EOF"
    echo "PDF_FILES<<EOF"
    printf '%s\n' "${pdf_files}"
    echo "EOF"
  } >> "$GITHUB_ENV"
fi

echo "Detected ROOT_FILES:"
printf '%s\n' "${root_files}"

