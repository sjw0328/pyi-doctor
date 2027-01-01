# Generate a third-party license file for a PyInstaller app

A PyInstaller executable contains Python and the packages used by the application. Many open source licenses require their text to be included when the software is redistributed. PyInstaller does not compile these texts into a single notice file.

pyi-doctor maps the bundled modules to their packages and writes the available license texts to one file.

## Quick start

```bash
pip install pyi-doctor
pyi-doctor build main.py
```

For a script that imports `requests` and `yaml`, `THIRD_PARTY_LICENSES.txt` contained the following sections:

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

The packages `certifi`, `charset-normalizer`, `idna` and `urllib3` are not imported by the script directly. They are dependencies of `requests`.

## Output files

| File | Location |
| --- | --- |
| `THIRD_PARTY_LICENSES.txt` | Next to the exe, in the release folder and inside the installer |
| `<app>-<version>.cdx.json` | Release folder. A CycloneDX 1.5 SBOM, a machine-readable list of packages, versions and licenses. |

The `--no-licenses` and `--no-sbom` options disable these files.

A single-file executable distributed on its own does not include the license file alongside it. Distribute both files, or make the license texts available within the application.

## Review before distribution

1. Compare the generated file with the application's dependencies.
2. Check the build output for packages without license metadata.
3. Identify licenses with conditions beyond a notice, such as the GPL or LGPL.
4. Add notices for components that are not Python packages, such as fonts, icons, audio files and manually added DLLs.

## Limits

- The license texts are taken from package metadata, which can be missing or incorrect.
- Packages loaded dynamically at run time may not be included.
- The generated file is a basis for further review and does not constitute legal advice. Compliance with license terms remains the responsibility of the distributor.

## Tested

pyi-doctor 2.3.3 on Linux with Python 3.13, `--target win`. The list above was taken from that build.

## Related

- [Inspect the contents of a PyInstaller exe](07-inspect-pyinstaller-exe-contents.md)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems. Its reports are informational and do not replace an independent license review.</sub>
