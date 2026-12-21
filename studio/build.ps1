param([string]$OutputName = 'RYUO Studio 0.5.0')
$ErrorActionPreference = 'Stop'
if ($OutputName -notmatch '^[A-Za-z0-9][A-Za-z0-9 ._-]{0,79}$' -or $OutputName.EndsWith('.')) { throw 'OutputName must be a simple portable-folder name.' }
# A parent PowerShell 7 process can put its modules before Windows PowerShell's.
# Import this shell's own built-in modules explicitly for both 5.1 and 7.
foreach ($ryuoModule in @('Microsoft.PowerShell.Utility','Microsoft.PowerShell.Security','Microsoft.PowerShell.Management')) {
    Import-Module (Join-Path $PSHOME ('Modules\' + $ryuoModule + '\' + $ryuoModule + '.psd1')) -Force
}
$ryuoProject = Split-Path -Parent $PSScriptRoot
$ryuoCache = Join-Path $PSScriptRoot 'tools'
$ryuoOutput = Join-Path (Join-Path $PSScriptRoot 'dist') $OutputName
$ryuoCompiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$ryuoLock = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'dependencies.json') -Raw | ConvertFrom-Json
New-Item -ItemType Directory -Path $ryuoCache,$ryuoOutput -Force | Out-Null
$ryuoPackage = Join-Path $ryuoCache 'webview2.nupkg'
if (-not (Test-Path -LiteralPath $ryuoPackage)) {
    Invoke-WebRequest -Uri $ryuoLock.webview2.url -OutFile $ryuoPackage
}
if ((Get-FileHash -LiteralPath $ryuoPackage -Algorithm SHA256).Hash -ne $ryuoLock.webview2.sha256) { throw 'WebView2 package hash mismatch.' }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$ryuoArchive = [System.IO.Compression.ZipFile]::OpenRead($ryuoPackage)
try {
    $ryuoEntries = @('lib/net462/Microsoft.Web.WebView2.Core.dll','lib/net462/Microsoft.Web.WebView2.WinForms.dll','runtimes/win-x64/native/WebView2Loader.dll')
    foreach ($ryuoEntryName in $ryuoEntries) {
        $ryuoEntry = $ryuoArchive.GetEntry($ryuoEntryName)
        if (-not $ryuoEntry) { throw ('Missing WebView2 input: ' + $ryuoEntryName) }
        $ryuoDestination = Join-Path $ryuoCache ([System.IO.Path]::GetFileName($ryuoEntryName))
        [System.IO.Compression.ZipFileExtensions]::ExtractToFile($ryuoEntry,$ryuoDestination,$true)
        $ryuoSignature = Get-AuthenticodeSignature -LiteralPath $ryuoDestination
        if ($ryuoSignature.Status -ne 'Valid' -or $ryuoSignature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') { throw 'Microsoft signature validation failed.' }
        Copy-Item -LiteralPath $ryuoDestination -Destination $ryuoOutput -Force
    }
    foreach ($ryuoEntry in $ryuoArchive.Entries) {
        if ($ryuoEntry.FullName -notmatch '/' -and $ryuoEntry.FullName -match 'LICENSE') {
            [System.IO.Compression.ZipFileExtensions]::ExtractToFile($ryuoEntry,(Join-Path $ryuoCache $ryuoEntry.Name),$true)
        }
    }
} finally { $ryuoArchive.Dispose() }
$ryuoCore = Join-Path $ryuoOutput 'Microsoft.Web.WebView2.Core.dll'
$ryuoForms = Join-Path $ryuoOutput 'Microsoft.Web.WebView2.WinForms.dll'
$ryuoSources = @((Join-Path $PSScriptRoot 'native\HostPolicy.cs'),(Join-Path $PSScriptRoot 'native\DraftStore.cs'),(Join-Path $PSScriptRoot 'native\Program.cs'))
& $ryuoCompiler /nologo /target:winexe /platform:x64 /optimize+ ('/out:' + (Join-Path $ryuoOutput 'RYUO Studio.exe')) /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Web.Extensions.dll ('/r:' + $ryuoCore) ('/r:' + $ryuoForms) $ryuoSources
if ($LASTEXITCODE -ne 0) { throw 'Native Studio build failed.' }
$ryuoConfiguration = '<?xml version="1.0"?><configuration><startup><supportedRuntime version="v4.0" sku=".NETFramework,Version=v4.8"/></startup></configuration>'
[System.IO.File]::WriteAllText((Join-Path $ryuoOutput 'RYUO Studio.exe.config'),$ryuoConfiguration)
$ryuoTests = Join-Path $PSScriptRoot 'tests\HostPolicyTests.exe'
& $ryuoCompiler /nologo /target:exe /r:System.Web.Extensions.dll ('/out:' + $ryuoTests) (Join-Path $PSScriptRoot 'native\HostPolicy.cs') (Join-Path $PSScriptRoot 'native\DraftStore.cs') (Join-Path $PSScriptRoot 'tests\HostPolicyTests.cs')
if ($LASTEXITCODE -ne 0) { throw 'Native policy test build failed.' }
& $ryuoTests
if ($LASTEXITCODE -ne 0) { throw 'Native policy tests failed.' }
$ryuoPython = (Get-Command python.exe -ErrorAction Stop).Source
$ryuoPythonSignature = Get-AuthenticodeSignature -LiteralPath $ryuoPython
if ($ryuoPythonSignature.Status -ne 'Valid' -or $ryuoPythonSignature.SignerCertificate.Subject -notmatch 'Python Software Foundation') { throw 'Expected signed local Python Software Foundation runtime.' }
& $ryuoPython (Join-Path $PSScriptRoot 'package.py') --output $ryuoOutput
if ($LASTEXITCODE -ne 0) { throw 'Private runtime packaging failed.' }
& (Join-Path $ryuoOutput 'runtime\python.exe') -I -B (Join-Path $PSScriptRoot 'tests\smoke_runtime.py')
if ($LASTEXITCODE -ne 0) { throw 'Private runtime smoke check failed.' }
Write-Output ('Windows app: ' + (Join-Path $ryuoOutput 'RYUO Studio.exe'))
