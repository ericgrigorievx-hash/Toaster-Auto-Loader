$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$runtime = Join-Path $root '.runtime'
$temp = Join-Path $env:TEMP ('PGE-Runtime-' + [Guid]::NewGuid().ToString('N'))
$errorFile = Join-Path $root 'runtime-setup-error.txt'
$pythonInstaller = Join-Path $temp 'python-3.11.9-amd64.exe'
$pythonUrl = 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe'

try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    New-Item -ItemType Directory -Path $temp -Force | Out-Null
    New-Item -ItemType Directory -Path $runtime -Force | Out-Null

    Write-Host 'Downloading official Python runtime...'
    Invoke-WebRequest -UseBasicParsing -Uri $pythonUrl -OutFile $pythonInstaller

    Write-Host 'Installing the runtime inside the application folder...'
    $args = @(
        '/quiet',
        'InstallAllUsers=0',
        ('TargetDir=' + $runtime),
        'Include_launcher=0',
        'Include_test=0',
        'Include_doc=0',
        'Include_dev=0',
        'Include_debug=0',
        'Include_symbols=0',
        'Include_pip=1',
        'Include_tcltk=1',
        'Shortcuts=0',
        'AssociateFiles=0',
        'PrependPath=0'
    )
    $process = Start-Process -FilePath $pythonInstaller -ArgumentList $args -Wait -PassThru
    if ($process.ExitCode -ne 0) {
        throw "Python runtime installation failed with exit code $($process.ExitCode)."
    }

    $python = Join-Path $runtime 'python.exe'
    if (-not (Test-Path $python)) {
        throw 'python.exe was not created in the local runtime folder.'
    }

    Write-Host 'Installing application libraries...'
    & $python -m pip install --disable-pip-version-check --no-warn-script-location --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw 'Failed to update pip.' }
    & $python -m pip install --disable-pip-version-check --no-warn-script-location -r (Join-Path $root 'requirements-runtime.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Failed to install application libraries.' }

    Remove-Item -LiteralPath $errorFile -Force -ErrorAction SilentlyContinue
    Write-Host 'Runtime is ready.'
}
catch {
    ($_ | Out-String) | Set-Content -LiteralPath $errorFile -Encoding UTF8
    Write-Error $_
    exit 1
}
finally {
    Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue
}
