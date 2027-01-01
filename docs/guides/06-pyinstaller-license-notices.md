# Generate a third-party license file for a PyInstaller app

A PyInstaller exe contains Python and the packages your app uses. Many open source licenses ask you to include their text when you redistribute the code, and PyInstaller does not collect those texts for you.

pyi-doctor looks at which modules ended up in the build, finds the packages they belong to and writes their license texts to one file.

## Quick start

```bash
pip install pyi-doctor
pyi-doctor build main.py
```

For a script that imports `requests` and `yaml`, `THIRD_PARTY_LICENSES.txt` had these sections, each with the license text:

```
Python 3.13.17
PyInstaller bootloader
certifi 2026.11.20
charset-normalizer 3.5.3
idna 3.22
PyYAML 6.0.5
requests 2.34.2
urllib3 2.8.1
```

Four of these are not imported by the script. They came in through `requests`.

## Where the files go

| File | Location |
| --- | --- |
| `THIRD_PARTY_LICENSES.txt` | Next to the exe, in the release folder and inside the installer |
| `<app>-<version>.cdx.json` | Release folder. A CycloneDX 1.5 SBOM: a list of packages, versions and licenses that other tools can read. |

`--no-licenses` and `--no-sbom` turn them off.

If you share only the single-file exe, the license file is not next to it. Share both, or show the text in your app.

## Check before you ship

1. Open the file and compare the list with your dependencies.
2. Look at the build output. A package without license metadata is reported there.
3. Look for licenses with conditions beyond a notice, such as GPL or LGPL.
4. Add notices for things that are not Python packages: fonts, icons, sounds, and DLLs you added yourself.

## Limits

- The texts come from package metadata, which can be missing or wrong.
- Packages loaded at run time by name can be missed.
- The file is a starting point for your own review, not legal advice. Complying with the license terms is up to you.

## Tested

pyi-doctor 2.3.3 on Linux with Python 3.13, `--target win`. The list above comes from that build.

## Related

- [See what is inside a PyInstaller exe](07-inspect-pyinstaller-exe-contents.md)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems. Its reports are informational and do not replace your own license review.</sub>
