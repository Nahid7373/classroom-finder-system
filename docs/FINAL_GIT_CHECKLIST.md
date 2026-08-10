# Final Git Checklist

## 1. Review Current Changes

From the project root:

```powershell
git status --short
```

Look carefully for temporary backup files.

Common files you usually **do not** want to commit:

```text
.env
venv/
uploads/
__pycache__/
*.pyc
*_before_*.py
*_backup*
parser_output/
```

Your existing `.gitignore` already ignores several of these, but manually review `git status`.

## 2. Add Final Documentation

After extracting the documentation package:

```powershell
git add README.md
git add docs
git add .env.example
```

## 3. Add Final Error Handling

If the error-page upgrade has been installed and tested:

```powershell
git add app\__init__.py
git add app\templates\errors
```

## 4. Check What Will Be Committed

```powershell
git status
```

Optional:

```powershell
git diff --cached --stat
```

and:

```powershell
git diff --cached
```

## 5. Create the Final Commit

Recommended message:

```powershell
git commit -m "Finalize Classroom Finder system, documentation and demo preparation"
```

## 6. Verify

```powershell
git status
```

Expected:

```text
nothing to commit, working tree clean
```

## 7. Add a Final Tag

A tag makes the exact presentation/submission version easy to recover.

```powershell
git tag -a v1.0-final -m "Final Classroom Finder project submission"
```

Check:

```powershell
git tag
```

## 8. If You Have a Remote Repository

Check:

```powershell
git remote -v
```

If a remote already exists:

```powershell
git push
git push --tags
```

Do not add a new remote unless you know the correct repository URL.

## 9. Final Backup

Create one ZIP copy of the project **after** the final commit.

Do not include `venv` if you want a smaller submission package; dependencies can be restored from `requirements.txt`.

## Suggested Final History Check

```powershell
git log --oneline -10
```

You should be able to identify:

- Major functional build
- UI/public search work
- Final error handling/documentation commit
- `v1.0-final` tag
