# Make a Windows setup.exe installer from a Python app

PyInstaller makes an exe or a folder, not an installer. For a setup wizard with a Start menu entry and an uninstaller, a second tool such as [Inno Setup](https://jrsoftware.org/isinfo.php) is needed. pyi-doctor runs both steps and writes the Inno Setup script for you.

## Quick start

On a Windows PC, in your project folder:

```bat
pip install pyi-doctor
pyi-doctor init --write
pyi-doctor build
```

The installer is written to `dist\release\<app>-<version>-setup.exe`.

If Inno Setup is not installed, pyi-doctor downloads a pinned version from its official GitHub release, checks the SHA-256 hash and unpacks it into its own cache. `--no-inno-download` turns this off. Inno Setup has its own license, so check its terms before you use it.

Prefer a window? Run `pyi-doctor` without arguments, choose your script and press *Make my program*.

## Set these before the first release

`pyi-doctor init --write` adds this table to `pyproject.toml`. Review the values:

```toml
[tool.pyi-doctor]
entry = "main.py"
name = "MyApp"
version = "1.0.0"
publisher = "Your Name"
icon = "assets/app.ico"
console = false                # false = window app, true = command-line app
app_id = "PUT-A-FIXED-GUID-HERE"   # init --write fills this in
```

Keep `app_id` the same in every version. Windows uses it to see that a new setup belongs to the installed app. With a different `app_id`, users get a second copy next to the old one.

## What the installer does

- Installs for the current user by default, without administrator rights
- Adds a Start menu entry, and a desktop shortcut if the user ticks the box
- Adds an uninstaller
- Shows your license page if `license_file` is set
- Has English and Korean wizard texts by default (`languages` changes this)

For an installer that asks for administrator rights, set `privileges = "admin"`.

## Building on Linux or macOS

Inno Setup runs on Windows, so there you get only the script. With `--target win` it is `dist/<app>.iss` and uses relative paths. Copy the `dist` folder to a Windows PC with Inno Setup and compile it:

```bat
"%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" dist\MyApp.iss
```

The path depends on your Inno Setup version. The setup file is written to `dist\installer`. The [example GitHub Actions workflow](../../examples/github-actions/cross-build-windows.yml) does the same on a Windows runner.

## Common problems

| Problem | What to check |
| --- | --- |
| The installer step says `SKIPPED` | The reason is on the same line: not on Windows, no network for the download, or Inno Setup could not be unpacked. The portable zip is still made. |
| A new version installs next to the old one | `app_id` changed, or it was not set and the name or publisher changed. |
| Windows shows an "unknown publisher" warning | The setup is not signed. `--sign` signs it with your own certificate. |

## Tested

pyi-doctor 2.3.3 on Linux: the `.iss` script was written. For this page no `setup.exe` was compiled. Under Wine 9 the installer step was skipped, because the Inno Setup 7.1.1 installer did not accept that Windows version. The project's CI compiles the script of an example app on a Windows runner.

## Related

- [Build a Windows exe from macOS or Linux](01-windows-exe-from-mac-or-linux.md)
- [PyInstaller exe flagged as a virus](02-pyinstaller-antivirus-false-positive.md)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. Test the installer on a clean Windows PC before you share it. pyi-doctor is not affiliated with Inno Setup.</sub>
