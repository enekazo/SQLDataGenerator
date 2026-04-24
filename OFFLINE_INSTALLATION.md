# Offline Installation Guide

This package contains all dependencies needed to install SQLDataGenerator on a server without internet access.

## Prerequisites on Target Server

- Python 3.10+ (must be installed)
- Windows (currently configured for Windows)

## Installation Steps

### 1. Transfer Package to Server

Copy the entire `SQLDataGenerator` folder to the target server. For example:
```
C:\SQLDataGenerator\
```

### 2. Install from Local Wheels

On the target server, open PowerShell and run:

```powershell
cd C:\SQLDataGenerator
python -m pip install --no-index --find-links .\wheels -r requirements.txt
python -m pip install --no-index --find-links .\wheels -e .
```

### 3. Verify Installation

```powershell
datagen profile list
```

If the command runs without errors, installation is complete.

## What's Included

- `wheels/` - All Python package wheels and dependencies
- `requirements.txt` - Python dependency list
- `setup.py` - Package configuration
- `datagen/` - Application source code
- `profiles/` - Profile configuration directory

## Troubleshooting

**Error: "No matching distribution found"**
- Ensure Python version matches (3.10+)
- On 64-bit Python, all wheels are compiled for x86_64
- If using different Python version, regenerate wheels on a matching machine

**Error: "datagen command not found"**
- Ensure you ran: `python -m pip install --no-index --find-links .\wheels -e .`
- Restart PowerShell after installation

**Oracle Connection Issues**
- Ensure Oracle Database 19c+ is accessible from this server
- Python-oracledb runs in "thin mode" — no Oracle Instant Client needed
- But Oracle Database server must be reachable on the configured host/port

## Creating Connection Profiles

After installation, create profiles locally:

```powershell
cd C:\SQLDataGenerator
datagen profile add mydb
```

Or manually create `profiles/mydb/profile.json`:
```json
{
  "name": "mydb",
  "host": "your.oracle.server",
  "port": 1521,
  "service_name": "ORCLPDB1",
  "schema": "HR",
  "user": "hr",
  "password": "your_password",
  "changes_per_minute": 60,
  "dml_weights": {
    "insert": 0.5,
    "update": 0.3,
    "delete": 0.2
  }
}
```

## Running the Generator

```powershell
# Extract schema
datagen schema extract mydb

# Start data generation
datagen start mydb

# Check status
datagen status

# Stop
datagen stop
```

## Additional Notes

- All passwords in profiles are stored locally — do not commit to version control
- The `profiles/` folder is in `.gitignore` to prevent credential leakage
- To transfer profiles between servers, manually edit `profiles/<name>/profile.json`
