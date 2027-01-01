# Generate a third-party license file for a PyInstaller build

pyi-doctor maps the modules in your build to the installed packages and writes a `THIRD_PARTY_LICENSES.txt` file. It also writes a CycloneDX SBOM.

## Steps

```bash
pyi-doctor build
```

The license file is placed in the portable folder, next to the exe, and in the release folder. The installer includes it as well. The SBOM is written to the release folder as `<app>-<version>.cdx.json`.

## Verified here

- Environment: Linux, pyi-doctor 2.3.3, cross build for Windows.
- Result: `THIRD_PARTY_LICENSES.txt` and the SBOM were written. The sample used only the standard library, so the license list had 0 packages.
- Add your dependencies and check that the file lists them before you ship.

## Limits

- The license data comes from package metadata. It can be missing or wrong, and packages that are loaded dynamically can be missed.
- Review the generated file before you distribute it.
- Complying with license terms remains your responsibility.

pyi-doctor is rule-based and may miss problems. Its reports are informational and do not replace your own license review. The software is provided "AS IS" under the MIT License.
