# PyInstaller exe flagged as a virus (false positive): what to check

Windows Defender or another antivirus product flags your exe, although your code is harmless. This is a common report for PyInstaller apps. One frequently cited reason is that PyInstaller ships a prebuilt bootloader, so the same startup code sits in many unrelated programs, including malware.

There is no setting that makes an exe pass every scanner. What you can do is remove known risk factors, then report the false positive.

## 1. See which risk factors your exe has

```bash
pip install pyi-doctor
pyi-doctor diagnose MyApp.exe
```

It works on any PyInstaller exe, also one that was not built with pyi-doctor. It reads the file and does not run it. Output for a plain `pyinstaller main.py` build (shortened):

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

The same script built with `pyi-doctor build` scored 25, because a version resource was added. The score compares your own builds. It is not a prediction of what a scanner will decide.

## 2. Remove the factors you can

| Factor | Points | What to change |
| --- | --- | --- |
| UPX compression | 30 | Build with `--noupx`. pyi-doctor does this by default. |
| Single-file exe (`--onefile`) | 20 | Share the folder build as a zip, or an installer. |
| No version information | 15 | Add a version resource. `pyi-doctor build` adds one. |
| No signature | 15 | Sign with a code signing certificate. You have to obtain the certificate yourself. |
| Prebuilt bootloader | 10 | Compile the bootloader yourself (see below). |
| Writable and executable section | 10 | Often a sign of a packer. Build without one. |
| Modules also common in malicious tools | 10 | Leave out keyboard hooks, screen capture and similar modules if the app does not need them. |
| Default PyInstaller icon | 5 | Set your own `.ico`. |

To compile the bootloader, install PyInstaller from source. This needs a C compiler (on Windows, for example the Visual Studio Build Tools).

Windows (cmd):

```bat
set PYINSTALLER_COMPILE_BOOTLOADER=1
pip install --force-reinstall --no-cache-dir --no-binary pyinstaller pyinstaller
```

Linux or macOS:

```bash
PYINSTALLER_COMPILE_BOOTLOADER=1 pip install --force-reinstall --no-cache-dir --no-binary pyinstaller pyinstaller
```

Then build again in the same environment. On Linux or macOS this changes native builds only: `--target win` uses the prebuilt Windows bootloader.

## 3. See which engines flag the file

This step needs a VirusTotal API key in the `VT_API_KEY` environment variable.

```bash
pyi-doctor scan MyApp.exe
```

Only the SHA-256 hash is sent. A new build is usually unknown to VirusTotal; `--upload` sends the file itself. VirusTotal shares uploaded files with its partners, so do not upload software you want to keep private.

## 4. Report the false positive

- Microsoft Defender: [submit the file to Microsoft](https://www.microsoft.com/en-us/wdsi/filesubmission).
- Other products: `pyi-doctor scan` prints the contact page for each engine that flags the file.

`pyi-doctor build` writes `av-submission-notes.txt` to the release folder. It has the file names, hashes and a short text you can paste into the form.

## Limits

- A low score does not mean that a file will not be flagged, and a high score does not mean that it will be.
- Each new build has a new hash, so a detection can come back after an update.
- The Microsoft Defender scan runs only on Windows.
- If you did not write the program yourself, do not assume that a detection is false.

## Tested

pyi-doctor 2.3.3. The two scores come from the same script, built with Windows Python 3.11 under Wine 9. The bootloader command was run on Linux only. No antivirus product was used for this page.

## Related

- [See what is inside a PyInstaller exe](07-inspect-pyinstaller-exe-contents.md)
- [Projects that changed their build after a detection](../../README.md#real-world-cases)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems or report problems that do not exist. It is not affiliated with Microsoft, VirusTotal or any antivirus vendor.</sub>
