param([string]$SourceCsv = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'SeatCollector\occupancy.csv'))
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (-not (Test-Path -LiteralPath $SourceCsv -PathType Leaf)) { throw "CSV not found: $SourceCsv" }
    if (-not (Test-Path '.git')) { throw 'Open this script from your cloned Git repository.' }
    $branch = git branch --show-current
    if ($LASTEXITCODE -ne 0 -or $branch -ne 'main') { throw 'Switch to the main branch first.' }
    $answer = Read-Host 'Copy and push this CSV to origin/main? This may publish the data. Type YES to continue'
    if ($answer -ne 'YES') { Write-Host 'Cancelled.'; return }
    $dest = Join-Path $PSScriptRoot 'data\occupancy.csv'
    if ([IO.Path]::GetFullPath($SourceCsv) -ne [IO.Path]::GetFullPath($dest)) {
        Copy-Item -LiteralPath $SourceCsv -Destination $dest -Force
    }
    git add -- data/occupancy.csv
    if ($LASTEXITCODE -ne 0) { throw 'git add failed.' }
    git diff --cached --quiet -- data/occupancy.csv
    if ($LASTEXITCODE -eq 0) { Write-Host 'CSV is unchanged.'; return }
    git commit --only -m ("Manual occupancy upload " + (Get-Date -Format 'yyyy-MM-dd HH:mm')) -- data/occupancy.csv
    if ($LASTEXITCODE -ne 0) { throw 'git commit failed.' }
    git push origin main
    if ($LASTEXITCODE -ne 0) { throw 'Push failed. Your local commit remains; resolve the Git error and push manually.' }
    Write-Host 'Uploaded. Check the Actions tab for deployment.'
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
} finally { Pop-Location }
