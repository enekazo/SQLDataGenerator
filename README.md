# Oracle Dummy Data Generator

A Python CLI service that connects to an Oracle 19c+ database, extracts the schema, saves reusable connection profiles, and continuously generates realistic `INSERT`, `UPDATE`, and `DELETE` operations at a configurable rate.

---

## Prerequisites

- Python 3.10+
- Oracle Database 19c / 21c / 23ai Free
- No Oracle Instant Client required (`python-oracledb` runs in thin mode)

---

## Installation

```bash
git clone https://github.com/enekazo/SQLDataGenerator.git
cd SQLDataGenerator
pip install -r requirements.txt
pip install -e .
```

---

## Quick Start

```bash
# 1. Create a profile
datagen profile add mydb

# 2. Test the connection
datagen profile test mydb

# 3. Extract the Oracle schema
datagen schema extract mydb

# 4. Start the worker (60 changes/min by default)
datagen start mydb

# 5. Check status
datagen status

# 6. Stop the worker
datagen stop
```

---

## Commands

### Profile Management

| Command | Description |
|---------|-------------|
| `datagen profile add <name>` | Create a new connection profile (interactive prompts) |
| `datagen profile list` | List all saved profiles |
| `datagen profile show [name]` | Show profile details (picker if name omitted) |
| `datagen profile test [name]` | Test Oracle connection |
| `datagen profile delete [name]` | Delete a profile |

### Schema

| Command | Description |
|---------|-------------|
| `datagen schema extract [name]` | Connect and extract table/column/key metadata |
| `datagen schema show [name]` | Pretty-print the extracted schema |

### Service Control

| Command | Description |
|---------|-------------|
| `datagen start [name]` | Start the background DML worker |
| `datagen stop` | Stop the running worker |
| `datagen status` | Show running/stopped status |

### Configuration

| Command | Description |
|---------|-------------|
| `datagen config set-rate <n> [name]` | Set changes per minute |
| `datagen config set-weights [name]` | Set INSERT/UPDATE/DELETE probability weights |

#### `set-weights` options
```
--insert FLOAT   INSERT probability weight  [default: 0.5]
--update FLOAT   UPDATE probability weight  [default: 0.3]
--delete FLOAT   DELETE probability weight  [default: 0.2]
```

---

## Profile Storage

Each profile is saved in its own folder:

```
profiles/
└── mydb/
    ├── profile.json   ← connection settings + rate + weights
    └── schema.json    ← Oracle schema snapshot (from schema extract)
```

### `profile.json` example

```json
{
  "name": "mydb",
  "host": "localhost",
  "port": 1521,
  "service_name": "FREEPDB1",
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

---

## Interactive Profile Picker

Any command that accepts an optional profile `name` will show an interactive arrow-key menu when the name is omitted:

```
? Select a profile
❯ mydb      →  hr@localhost:1521/FREEPDB1
  testdb    →  scott@10.0.0.5:1521/ORCL
```

---

## Worker Log

The background worker writes logs to `.datagen-worker.log` in the project root. View with:

```bash
Get-Content .datagen-worker.log -Wait   # PowerShell
# or
tail -f datagen-worker.log              # Linux/macOS
```

---

## Data Generation

Column values are generated using [Faker](https://faker.readthedocs.io/) mapped to Oracle data types:

| Oracle Type | Generator |
|-------------|-----------|
| `VARCHAR2`, `CHAR` | `faker.name()`, `faker.word()`, `faker.email()`, etc. (length-capped) |
| `NUMBER` (integer) | `random.randint()` |
| `NUMBER` (decimal) | `random.uniform()` |
| `DATE`, `TIMESTAMP` | `faker.date_time_between()` |
| `CLOB` | `faker.paragraph()` |
| `FLOAT` | `random.uniform()` |
| Foreign key column | Random sample from parent table's PK |
