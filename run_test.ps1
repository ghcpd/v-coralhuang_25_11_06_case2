# PowerShell test helper
try {
    python -m pip install -r requirements.txt
} catch {
    Write-Host "Pip install failed; continuing if packages are present."
}

python test_runner.py
Get-Content -Path raw_results.json
Get-Content -Path output.json
