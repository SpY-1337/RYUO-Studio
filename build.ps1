param([string]$SdkPath,[switch]$Clean,[switch]$Compact)
$ErrorActionPreference = 'Stop'
$sdk = if ($SdkPath) { (Resolve-Path -LiteralPath $SdkPath).Path } else { Join-Path $PSScriptRoot 'tools\android-sdk' }
$jdk = 'C:\Program Files\Eclipse Adoptium\jdk-17.0.21.9-hotspot'
if (-not (Test-Path -LiteralPath $sdk)) { throw 'Android SDK missing; see README.md' }
$env:JAVA_HOME = $jdk
$env:ANDROID_HOME = $sdk
$env:ANDROID_USER_HOME = Join-Path $sdk '.user'
$key = Join-Path $PSScriptRoot 'tools\debug.keystore'
if (-not (Test-Path -LiteralPath $key)) {
    & (Join-Path $jdk 'bin\keytool.exe') -genkeypair -keystore $key -storepass android -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname 'CN=Android Debug,O=Android,C=US'
    if ($LASTEXITCODE -ne 0) { throw 'Could not create local development signing key' }
}
('sdk.dir=' + ($sdk -replace '\\','/')) | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'android\local.properties') -Encoding ascii
$gradleCache = Join-Path $env:USERPROFILE '.gradle\wrapper\dists\gradle-8.11.1-bin'
$gradle = Get-ChildItem -LiteralPath $gradleCache -Filter 'gradle.bat' -Recurse -File | Select-Object -First 1 -ExpandProperty FullName
if (-not $gradle) { throw 'Gradle8.11.1 missing; see README.md' }
Push-Location (Join-Path $PSScriptRoot 'android')
try {
    $ryuoBuildTasks = @('testDebugUnitTest',$(if ($Compact) { 'assembleRelease' } else { 'assembleDebug' }))
    if ($Clean) {
        $ryuoAndroidRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'android')).Path
        foreach ($ryuoRelativeBuild in @('build','app\build')) {
            $ryuoResolvedBuild = [System.IO.Path]::GetFullPath((Join-Path $ryuoAndroidRoot $ryuoRelativeBuild))
            if (-not $ryuoResolvedBuild.StartsWith($ryuoAndroidRoot + '\', [System.StringComparison]::OrdinalIgnoreCase)) { throw 'Clean target escapes Android workspace.' }
        }
        $ryuoBuildTasks = @('clean') + $ryuoBuildTasks
    }
    & $gradle --no-daemon $ryuoBuildTasks --console=plain
    if ($LASTEXITCODE -ne 0) { throw 'Android build or tests failed' }
} finally { Pop-Location }
