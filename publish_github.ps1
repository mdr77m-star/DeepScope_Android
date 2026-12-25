param(
    [string]$RepositoryName = "DeepScope-Android",
    [ValidateSet("private", "public")]
    [string]$Visibility = "private"
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Require-Command([string]$Name) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Required command '$Name' was not found. Install Git and GitHub CLI first."
    }
}

Require-Command "git"
Require-Command "gh"

Write-Host "Checking GitHub authentication..." -ForegroundColor Cyan
gh auth status
if ($LASTEXITCODE -ne 0) {
    throw "GitHub CLI is not authenticated. Run: gh auth login"
}

$login = (gh api user --jq .login).Trim()
$userId = (gh api user --jq .id).Trim()
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($login)) {
    throw "Could not read the authenticated GitHub account."
}

if ($RepositoryName -notmatch '^[A-Za-z0-9._-]+$') {
    throw "RepositoryName may contain only letters, numbers, dots, underscores, and hyphens."
}

$repoFullName = "$login/$RepositoryName"
$repoUrl = "https://github.com/$repoFullName.git"

if (-not (Test-Path ".git")) {
    git init
    if ($LASTEXITCODE -ne 0) { throw "git init failed." }
}

git branch -M main
if ($LASTEXITCODE -ne 0) { throw "Could not set the main branch." }

# Use GitHub's privacy-preserving noreply identity for this repository only.
git config user.name $login
git config user.email "$userId+$login@users.noreply.github.com"

git add -A
if ($LASTEXITCODE -ne 0) { throw "git add failed." }
git diff --cached --quiet
if ($LASTEXITCODE -eq 1) {
    git commit -m "Prepare DeepScope Android project"
    if ($LASTEXITCODE -ne 0) { throw "git commit failed." }
} elseif ($LASTEXITCODE -ne 0) {
    throw "Could not inspect staged changes."
} else {
    Write-Host "No new local changes to commit." -ForegroundColor Yellow
}

# Reuse the repository if it already exists; otherwise create it.
gh repo view $repoFullName *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Creating $repoFullName ($Visibility)..." -ForegroundColor Cyan
    if ($Visibility -eq "private") {
        gh repo create $RepositoryName --private --description "DeepScope Android: authorized subdomain discovery and DNS/TLS/SNI diagnostics" 
    } else {
        gh repo create $RepositoryName --public --description "DeepScope Android: authorized subdomain discovery and DNS/TLS/SNI diagnostics"
    }
    if ($LASTEXITCODE -ne 0) { throw "GitHub repository creation failed." }
}

$origin = git remote get-url origin 2>$null
if ($LASTEXITCODE -eq 0 -and $origin) {
    if ($origin -notmatch [regex]::Escape("github.com/$repoFullName")) {
        throw "The existing origin remote points to '$origin', not '$repoFullName'. Remove or correct it before publishing."
    }
} else {
    git remote add origin $repoUrl
    if ($LASTEXITCODE -ne 0) { throw "Could not add the origin remote." }
}

Write-Host "Pushing source to GitHub..." -ForegroundColor Cyan
git push -u origin main
if ($LASTEXITCODE -ne 0) { throw "Push failed. Check repository permissions and try again." }

Write-Host "Published successfully: https://github.com/$repoFullName" -ForegroundColor Green
Write-Host "The Android APK workflow will start after the push. Download its artifact from the Actions tab." -ForegroundColor Green
