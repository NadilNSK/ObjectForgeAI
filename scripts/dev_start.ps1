<#
.SYNOPSIS
    ObjectForge AI Local Development Startup Script.
.DESCRIPTION
    Validates infrastructure containers, runs database migrations, executes diagnostics,
    and displays service endpoints.
#>

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "      ObjectForge AI — Development Environment Launcher     " -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# 0. Check virtual environment
if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    Write-Host "  ✗ Virtual environment not found at .venv\. Run: python -m venv .venv" -ForegroundColor Red
    exit 1
}

$env:PYTHONPATH = (Get-Location).Path

# 1. Check Docker Containers
Write-Host "`n[1/3] Verifying Infrastructure Containers..." -ForegroundColor Yellow
$containers = docker ps --filter "name=objectforge-" --format "{{.Names}}: {{.Status}}" 2>$null
if ($containers) {
    $containers | ForEach-Object { Write-Host "  ✓ $_" -ForegroundColor Green }
} else {
    Write-Host "  ! Starting docker-compose services..." -ForegroundColor Yellow
    docker compose up -d
}

# 2. Run Database Migrations (with alembic fallback)
Write-Host "`n[2/3] Applying Database Migrations..." -ForegroundColor Yellow
$alembicExe = ".\.venv\Scripts\alembic.exe"
if (Test-Path $alembicExe) {
    try {
        & $alembicExe upgrade head
        Write-Host "  ✓ Migrations applied successfully." -ForegroundColor Green
    } catch {
        Write-Host "  ! Alembic migration failed, falling back to table creation..." -ForegroundColor Yellow
        try {
            & .\.venv\Scripts\python.exe -c "from apps.api.db.base import create_all_tables; create_all_tables()"
            Write-Host "  ✓ Tables created via fallback." -ForegroundColor Green
        } catch {
            Write-Host "  ✗ Database initialization error: $_" -ForegroundColor Red
        }
    }
} else {
    Write-Host "  ! alembic.exe not found, using direct table creation..." -ForegroundColor Yellow
    try {
        & .\.venv\Scripts\python.exe -c "from apps.api.db.base import create_all_tables; create_all_tables()"
        Write-Host "  ✓ Tables created via fallback." -ForegroundColor Green
    } catch {
        Write-Host "  ✗ Database initialization error: $_" -ForegroundColor Red
    }
}

# 3. Check Backing Services Health
Write-Host "`n[3/3] Running Service Diagnostics..." -ForegroundColor Yellow
if (Test-Path "scripts\check_services.py") {
    & .\.venv\Scripts\python.exe scripts\check_services.py
} else {
    Write-Host "  ! Diagnostics script not found (scripts\check_services.py)" -ForegroundColor Yellow
}

Write-Host "`n============================================================" -ForegroundColor Cyan
Write-Host "Local Services Ready:" -ForegroundColor Green
Write-Host "  • FastAPI Gateway: http://localhost:8000 (Docs: /docs, Health: /api/health)" -ForegroundColor White
Write-Host "  • Web Application: http://localhost:3000" -ForegroundColor White
Write-Host "  • PostgreSQL:      localhost:5433 (DB: objectforge_db)" -ForegroundColor White
Write-Host "  • Redis Queue:     localhost:6380" -ForegroundColor White
Write-Host "  • MinIO Console:   http://localhost:9011 (API: 9010, user: minioadmin)" -ForegroundColor White
Write-Host "`nTo start services in separate terminals:" -ForegroundColor Yellow
Write-Host "  1. API:    .\.venv\Scripts\uvicorn.exe apps.api.main:app --reload --port 8000" -ForegroundColor Gray
Write-Host "  2. Worker: .\.venv\Scripts\celery.exe -A apps.worker.celery_app worker -l info" -ForegroundColor Gray
Write-Host "  3. Web UI: cd apps\web && npm run dev" -ForegroundColor Gray
Write-Host "============================================================`n" -ForegroundColor Cyan
