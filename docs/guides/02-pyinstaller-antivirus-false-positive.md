# PyInstaller exe flagged by antivirus (false positive): what to check

PyInstaller apps are sometimes flagged by antivirus software even when they are harmless. pyi-doctor can score an exe against commonly cited risk factors and show what to change. It cannot predict what an antivirus product will decide.

## Steps

Score an existing exe:

```bash
pyi-doctor diagnose MyApp.exe
```

Look up which engines flag a file (needs a `VT_API_KEY` environment variable):

```bash
pyi-doctor scan MyApp.exe
```

Run the lookup as part of a build:

```bash
pyi-doctor build --virustotal lookup
```

The release folder has an `av-submission-notes.txt` file with the file hashes and text for false-positive reports. It links the Microsoft submission page, and detections from the lookup are added to it.

## Risk factors checked

The score looks at factors such as UPX compression, a missing version resource, an unsigned file, the prebuilt bootloader, and the default icon. Changing these factors does not guarantee a clean result.

## Sample output

A sample app built on Linux with pyi-doctor 2.3.3 scored 30/100 (MEDIUM). The factors were `unsigned`, `stock_bootloader` and `default_icon`. An icon and a code signing certificate are the settings related to two of them.

## Limits

- The check is rule-based. A low score does not mean an antivirus product will not flag the file.
- VirusTotal results depend on a third-party service and can change after a build.
- Defender scanning is available only on Windows.

pyi-doctor is rule-based and may miss problems or report problems that do not exist. Its reports are informational. The software is provided "AS IS" under the MIT License.
