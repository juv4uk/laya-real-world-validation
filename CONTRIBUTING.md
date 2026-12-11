# CONTRIBUTING Guide

## Setting up development environment

1. Clone repository: git clone https://github.com/juv4uk/laya-real-world-validation.git

2. Create virtual environment: .\.venv-cu126\Scripts\python.exe -m venv .venv && .\.venv-cu126\Scripts\activate.ps1

3. Install dependencies: pip install -e .

4. Run tests: .\.venv-cu126\Scripts\python.exe real_world\tools\rw_selftest.py

## Adding real incidents

1. Create incident following ANNOTATION_GUIDE.md

2. Validate: .\.venv-cu126\Scripts\python.exe real_world\tools\rw_validate.py --file real_world\intake.jsonl --real-only

3. Add to split: .\.venv-cu126\Scripts\python.exe real_world\tools\rw_split.py --source real_world\intake.jsonl --out-dir real_world --require-real

4. Validate splits: .\.venv-cu126\Scripts\python.exe real_world\tools\rw_manifest.py --verify --out-dir real_world

## Pull Request process

1. Fork repository

2. Create branch: git checkout -b feature/xxx

3. Make changes

4. Run tests: .\.venv-cu126\Scripts\python.exe real_world\tools\rw_selftest.py

5. Commit: git commit -m " feat: description\n
