# PyInstaller how-to guides

These guides cover common tasks and problems when packaging Python applications with PyInstaller. They use [pyi-doctor](../../README.md) and include the equivalent PyInstaller method where applicable.

## Troubleshooting

| Problem | Guide |
| --- | --- |
| An antivirus product flags the executable | [PyInstaller exe flagged as a virus (false positive)](02-pyinstaller-antivirus-false-positive.md) |
| `ModuleNotFoundError` or a missing data file | [ModuleNotFoundError or missing file in the exe](03-pyinstaller-missing-module-error.md) |
| The application starts repeatedly | [PyInstaller exe starts repeatedly when multiprocessing is used](05-pyinstaller-multiprocessing-reopens-app.md) |
| The executable is too large, or its contents are unknown | [Inspect the contents of a PyInstaller exe](07-inspect-pyinstaller-exe-contents.md) |

## Building and distribution

| Task | Guide |
| --- | --- |
| Build a Windows executable on macOS or Linux | [Build a Windows exe from macOS or Linux](01-windows-exe-from-mac-or-linux.md) |
| Create a `setup.exe` with an uninstaller | [Make a Windows setup.exe installer](04-windows-installer-from-python-app.md) |
| Build with a specific Python version | [Build a PyInstaller exe with a specific Python version](08-pyinstaller-specific-python-version.md) |
| Generate license notices for bundled packages | [Generate a third-party license file](06-pyinstaller-license-notices.md) |

## Getting started

```bash
pip install pyi-doctor
pyi-doctor
```

Running `pyi-doctor` without arguments opens the graphical interface.

Each guide includes a **Tested** section that states the test environment and the cases that were not tested. Errors and omissions can be reported through [GitHub Issues](https://github.com/sjw0328/pyi-doctor/issues).

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is an independent project and is not affiliated with the PyInstaller project.</sub>
