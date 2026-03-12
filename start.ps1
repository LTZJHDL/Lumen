$ProjectRoot = $PSScriptRoot
$BackendRoot = Join-Path $ProjectRoot 'backend'
$FrontendRoot = Join-Path $ProjectRoot 'frontend-v2'
$BackendPython = Join-Path $BackendRoot 'venv\Scripts\python.exe'
$BackendArgs = '-NoExit', '-Command', "& '$BackendPython' -m uvicorn main:app --reload"
$FrontendArgs = '-NoExit', '-Command', 'npm run dev'

Write-Host 'Starting Lumen...'

# Start Backend
Start-Process -FilePath 'powershell' -ArgumentList $BackendArgs -WorkingDirectory $BackendRoot -WindowStyle Normal

# Start Frontend v2
Start-Process -FilePath 'powershell' -ArgumentList $FrontendArgs -WorkingDirectory $FrontendRoot -WindowStyle Normal

Write-Host 'Services starting!'
Write-Host '  Backend:  http://localhost:8000'
Write-Host '  Frontend: http://localhost:5173'
