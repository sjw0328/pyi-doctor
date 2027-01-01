# Make a Windows setup.exe installer from a Python app

pyi-doctor writes an Inno Setup script for your PyInstaller build and compiles it into a setup wizard on Windows.

## Steps

On a Windows PC with your project folder:

```bash
pip install pyi-doctor
pyi-doctor build
```

The installer is written to the release folder as `<app>-<version>-setup.exe`.

If Inno Setup is not installed, pyi-doctor downloads the pinned Inno Setup release into its cache first, then checks its SHA-256 hash.

## What the installer does

- Installs per user by default
- Creates a Start menu entry and an optional desktop shortcut
- Includes an uninstaller
- Uses a fixed AppId so that later versions upgrade the same app. Run `pyi-doctor init --write` to create one before your first release.

## Verified here

- Environment: Linux, pyi-doctor 2.3.3.
- Result: the `.iss` script was written. The installer step was skipped, because Inno Setup runs only on Windows.
- Not verified: no setup.exe was compiled here.

## Limits

- The setup.exe is compiled only on Windows.
- Set the AppId before the first release. Changing it later means users get a second installed copy.

pyi-doctor is rule-based and may miss problems. Test the installer on a clean Windows PC before you share it. The software is provided "AS IS" under the MIT License.
