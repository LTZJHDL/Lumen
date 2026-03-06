$ProjectRoot = $PSScriptRoot

Write-Host "Starting Lumen..."

# Start Backend
Start-Process -FilePath "powershell" -ArgumentList "-NoExit -Command `"cd '$ProjectRoot\backend'; .\venv\Scripts\activate; uvicorn main:app --reload`"" -WindowStyle Normal

# Start Frontend v2
Start-Process -FilePath "powershell" -ArgumentList "-NoExit -Command `"cd '$ProjectRoot\frontend-v2'; npm run dev`"" -WindowStyle Normal

Write-Host "Services starting!"
Write-Host "  Backend:  http://localhost:8000"
Write-Host "  Frontend: http://localhost:5173"
