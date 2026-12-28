$ErrorActionPreference = 'Stop'
$python = if ($env:FAST_READER_PYTHON) { $env:FAST_READER_PYTHON }
          elseif (Get-Command py -ErrorAction SilentlyContinue) { 'py' }
          else { 'python' }
$options = if ($python -eq 'py') { '-3.12' }
if ($options) { & $python $options "$PSScriptRoot/scripts/setup_env.py" @args }
else { & $python "$PSScriptRoot/scripts/setup_env.py" @args }
exit $LASTEXITCODE
