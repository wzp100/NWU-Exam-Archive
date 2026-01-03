param(
  [Parameter(Mandatory = $true)]
  [string]$Path
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$mainTex = Resolve-Path $Path

$env:TEXINPUTS = "$repoRoot\\common\\;$repoRoot\\common\\logos\\;" + ($env:TEXINPUTS ?? "")

& latexmk -xelatex -interaction=nonstopmode -file-line-error -halt-on-error -cd $mainTex.Path

