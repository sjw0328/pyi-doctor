# PyInstaller how-to guides

Find your problem, open the page, copy the command. The guides use [pyi-doctor](../../README.md), and where there is a plain PyInstaller way, they show that too.

## Something is wrong with my exe

| What you see | Guide |
| --- | --- |
| Windows Defender or another antivirus flags it | [PyInstaller exe flagged as a virus](02-pyinstaller-antivirus-false-positive.md) |
| `ModuleNotFoundError`, or a data file is missing | [Missing module or file in the exe](03-pyinstaller-missing-module-error.md) |
| The app keeps opening itself | [multiprocessing reopens the app](05-pyinstaller-multiprocessing-reopens-app.md) |
| The exe is too large, or I want to see what is in it | [See what is inside an exe](07-inspect-pyinstaller-exe-contents.md) |

## I want to build or share something

| Goal | Guide |
| --- | --- |
| A Windows exe, but I have a Mac or Linux | [Build a Windows exe from macOS or Linux](01-windows-exe-from-mac-or-linux.md) |
| A `setup.exe` with an uninstaller | [Make a Windows installer](04-windows-installer-from-python-app.md) |
| An exe with a certain Python version | [Choose the Python version](08-pyinstaller-specific-python-version.md) |
| The license texts of the packages I ship | [Third-party license file](06-pyinstaller-license-notices.md) |

## New here?

```bash
pip install pyi-doctor
pyi-doctor
```

A window opens. Choose your script, check the settings and press *Make my program*.

Each guide ends with a **Tested** section that says what was run for it and what was not. Something wrong or missing? Open an [issue](https://github.com/sjw0328/pyi-doctor/issues).

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is an independent project and is not affiliated with the PyInstaller project.</sub>
