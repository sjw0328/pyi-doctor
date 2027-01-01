# PyInstaller exe flagged as a virus (false positive)

Antivirus products, including Microsoft Defender, sometimes flag harmless applications packaged with PyInstaller. A frequently cited reason is the prebuilt bootloader: the same startup code is present in many unrelated programs, including malware.

No setting ensures that an executable passes every scanner. The practical approach is to reduce known risk factors and to report the false positive to the vendor.

## 1. Identify the risk factors

```bash
pip install pyi-doctor
pyi-doctor diagnose MyApp.exe
```

The command accepts any PyInstaller executable, including those not built with pyi-doctor. It reads the file without running it. Example output for a `pyinstaller main.py` build (abridged):

```
main.exe
  risk score : 40/100 (MEDIUM)  [indicator only]
  - [15] no version information resource
         -> Embed a version resource (pyi-doctor does this automatically on Windows builds).
  - [15] no Authenticode signature
         -> Sign the executable and installer with a code-signing certificate (signtool).
  - [10] prebuilt PyInstaller bootloader from the wheel
         -> Rebuild the PyInstaller bootloader from source so the stub differs from the widely shared prebuilt one.
```

The same script built with `pyi-doctor build` scored 25 because a version resource was added. The score is intended for comparing builds of the same application. It does not predict the verdict of any scanner.

## 2. Reduce the risk factors

| Factor | Points | Recommended change |
| --- | --- | --- |
| UPX compression | 30 | Build with `--noupx`. pyi-doctor does this by default. |
| Single-file exe (`--onefile`) | 20 | Distribute the folder build as a zip archive, or use an installer. |
| No version information | 15 | Add a version resource. `pyi-doctor build` adds one. |
| No signature | 15 | Sign the file with a code signing certificate, which must be obtained separately. |
| Prebuilt bootloader | 10 | Compile the bootloader from source (see below). |
| Writable and executable section | 10 | Often indicates a packer. Build without one. |
| Modules also common in malicious tools | 10 | Exclude modules for keyboard hooks, screen capture and similar functions if they are not required. |
| Default PyInstaller icon | 5 | Specify a custom `.ico` file. |

Installing PyInstaller from source compiles the bootloader. This requires a C compiler, for example the Visual Studio Build Tools on Windows.

Windows (cmd):

```bat
set PYINSTALLER_COMPILE_BOOTLOADER=1
pip install --force-reinstall --no-cache-dir --no-binary pyinstaller pyinstaller
```

Linux or macOS:

```bash
PYINSTALLER_COMPILE_BOOTLOADER=1 pip install --force-reinstall --no-cache-dir --no-binary pyinstaller pyinstaller
```

Rebuild the application in the same environment afterwards. On Linux and macOS, this affects native builds only; `--target win` uses the prebuilt Windows bootloader.

## 3. Check the file on VirusTotal

This step needs a VirusTotal API key in the `VT_API_KEY` environment variable.

```bash
pyi-doctor scan MyApp.exe
```

By default, only the SHA-256 hash is sent. New builds are usually unknown to VirusTotal; the `--upload` option submits the file itself. VirusTotal shares uploaded files with its partners. Confidential software should not be uploaded.

## 4. Report the false positive

- Microsoft Defender: [submit the file to Microsoft](https://www.microsoft.com/en-us/wdsi/filesubmission).
- Other products: `pyi-doctor scan` prints the contact page for each engine that flags the file.

`pyi-doctor build` writes `av-submission-notes.txt` to the release folder. It contains the file names, hashes and a short text for the submission form.

## Limits

- A low score does not mean that a file will not be flagged, and a high score does not mean that it will be.
- A new build normally has a different hash, so a detection can recur after an update.
- The Microsoft Defender scan runs only on Windows.
- A detection in a program from another source should not be assumed to be false.

## Tested

pyi-doctor 2.3.3. The two scores come from the same script, built with Windows Python 3.11 under Wine 9. The bootloader command was run on Linux only. No antivirus product was tested.

## Related

- [Inspect the contents of a PyInstaller exe](07-inspect-pyinstaller-exe-contents.md)
- [Projects that changed their build configuration after a detection](../../README.md#real-world-cases)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems or report problems that do not exist. It is not affiliated with Microsoft, VirusTotal or any antivirus vendor.</sub>
