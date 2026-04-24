# Transfer & Installation Checklist

Use this checklist when deploying SQLDataGenerator to an air-gapped server.

## Pre-Transfer Checklist

- [ ] Verify target server has Python 3.10+ installed
- [ ] Confirm Oracle Database server is reachable from target (test connection if possible)
- [ ] Decide on installation directory (e.g., `C:\SQLDataGenerator`)
- [ ] Prepare transfer method (USB, SFTP, etc.)

## Package Contents

The `SQLDataGenerator-offline-YYYYMMDD.zip` contains:

```
SQLDataGenerator/
├── datagen/                      # Source code
├── wheels/                       # All Python dependencies (pre-downloaded)
├── profiles/                     # Configuration profiles (ignored by git)
├── oracle_datagen.egg-info/      # Package metadata
├── requirements.txt              # Dependency list
├── setup.py                      # Package installer
├── OFFLINE_INSTALLATION.md       # Detailed guide
├── install-offline.bat           # Windows batch installer
├── install-offline.ps1           # PowerShell installer
└── README.md                     # Project overview
```

## Transfer Steps

### Option A: USB/External Drive

1. Copy `SQLDataGenerator-offline-YYYYMMDD.zip` to USB drive
2. Insert USB into target server
3. Copy zip to target directory (e.g., `C:\`)
4. Extract zip: `Expand-Archive -Path SQLDataGenerator-offline-YYYYMMDD.zip -DestinationPath C:\`

### Option B: SFTP/SCP (if available)

```bash
scp SQLDataGenerator-offline-YYYYMMDD.zip user@server:C:\
```

Then extract on target:
```powershell
Expand-Archive -Path SQLDataGenerator-offline-YYYYMMDD.zip -DestinationPath C:\
```

### Option C: Network Share

1. Copy zip to shared folder
2. Mount share on target server
3. Copy to local disk
4. Extract

## Installation Steps (On Target Server)

### Using PowerShell (Recommended)

```powershell
cd C:\SQLDataGenerator
powershell -ExecutionPolicy Bypass -File install-offline.ps1
```

### Using Command Prompt (Batch)

```cmd
cd C:\SQLDataGenerator
install-offline.bat
```

### Manual Installation

```powershell
cd C:\SQLDataGenerator
python -m pip install --no-index --find-links .\wheels -r requirements.txt
python -m pip install --no-index --find-links .\wheels -e .
```

## Post-Installation Verification

```powershell
# Verify installation
datagen --help

# List profiles (should be empty initially)
datagen profile list

# Verify Python packages
python -m pip list | findstr datagen
```

Expected output:
```
oracle-datagen           0.1.0
```

## Creating First Profile

Manual profile creation (no interactive prompts in automation):

```powershell
# Create profile directory
mkdir profiles\prod-db

# Create profile.json
$profile = @{
    name = "prod-db"
    host = "oracle.server.local"
    port = 1521
    service_name = "ORCLPDB1"
    schema = "HR"
    user = "hr"
    password = "SecurePassword!"
    changes_per_minute = 60
    dml_weights = @{
        insert = 0.5
        update = 0.3
        delete = 0.2
    }
} | ConvertTo-Json

$profile | Out-File -FilePath "profiles\prod-db\profile.json" -Encoding UTF8
```

## Running the Generator

### Extract Schema (First Time Only)

```powershell
datagen schema extract prod-db
```

This creates `profiles/prod-db/schema.json` with table metadata.

### Start Generator

```powershell
datagen start prod-db
```

Logs go to `datagen-worker.log` in the current directory.

### Monitor Progress

```powershell
# View last 50 lines
Get-Content datagen-worker.log -Tail 50

# Follow log in real-time
Get-Content datagen-worker.log -Wait

# Count operations
Get-Content datagen-worker.log | Select-String "INFO" | Measure-Object
```

### Stop Generator

```powershell
datagen stop
```

## Troubleshooting

### "Python is not installed"

Install Python 3.10+ from python.org. During installation, ensure:
- ✓ "Add Python to PATH" is checked
- ✓ Select "Install for all users"

Restart PowerShell after Python installation.

### "pip: command not found"

```powershell
python -m pip --version
```

If this works, use: `python -m pip` instead of `pip`

### "datagen: command not found"

After installing, restart PowerShell/Command Prompt. If still fails:

```powershell
python -m datagen.cli profile list
```

### Cannot connect to Oracle

Check:
1. Oracle server is reachable: `Test-NetConnection oracle.server.local -Port 1521`
2. Service name is correct: `datagen profile show prod-db`
3. Credentials are correct: `datagen profile test prod-db`

### Import error for dependencies

Regenerate wheels on a matching Python version:

```powershell
python -m pip download -r requirements.txt -d wheels
```

Re-run installation.

## Additional Resources

- Full guide: See `OFFLINE_INSTALLATION.md`
- Profiles format: Check `profiles/` examples
- Schema extraction: Output in `profiles/<name>/schema.json`
- Logs location: `datagen-worker.log`

## Support

If issues persist, check:
1. Python version: `python --version` (must be 3.10+)
2. Wheel compatibility: All wheels are for Windows x86-64
3. Oracle connectivity: Network and firewall rules
4. Disk space: Ensure enough space for generated data and logs
