# PyInstaller exe keeps opening itself: multiprocessing

You start the exe and it opens again and again, or a second window appears as soon as the app uses `multiprocessing`. With `python main.py` the same code works.

On Windows, `multiprocessing` starts each worker by running `sys.executable` again. In a normal Python this is `python.exe`. In a PyInstaller exe it is your app, so each worker starts the whole app, which starts more workers.

If it is happening now, end the app in Task Manager, or in cmd: `taskkill /F /IM MyApp.exe`. This closes every running copy, including unsaved work.

## Fix it in your code

Call `freeze_support()` as the first line of the main block:

```python
import multiprocessing


def square(n):
    return n * n


if __name__ == "__main__":
    multiprocessing.freeze_support()
    with multiprocessing.Pool(2) as pool:
        print(pool.map(square, [1, 2, 3]))
```

Windows and the code that opens them belong inside the main block too. Code outside it also runs in every worker.

## Or let the build handle it

```bash
pip install pyi-doctor
pyi-doctor build main.py
```

A native build adds a small runtime hook, so a worker runs only its own work even when the app does not call `freeze_support()`. This also covers workers started by a library.

**The Windows cross build does not add this hook** (`--target win`, version 2.3.3). Call `freeze_support()` yourself if you build that way.

## What the difference looks like

The example above without `freeze_support()` and with a `print` outside the main block to count the starts. Builds that did not finish were stopped after 15 seconds.

| Build | Result |
| --- | --- |
| `pyinstaller main.py` | The app started 89 times and never printed the result. |
| `pyi-doctor build` | The app started once, with two workers, and printed `[1, 4, 9]`. |
| `pyi-doctor build --target win` | The app started 77 times and never printed the result. |
| `pyi-doctor build --target win`, with `freeze_support()` | Printed `[1, 4, 9]`. |

## Still opening twice?

- **The app starts itself.** `subprocess.run([sys.executable, ...])` starts your exe, not Python. Guard it with `if not getattr(sys, "frozen", False):`. `pyi-doctor check` warns about this.
- **It happened only during the build.** pyi-doctor starts the app once as a test and then closes it on purpose.

If neither applies, open an [issue](https://github.com/sjw0328/pyi-doctor/issues) with a small example and the versions of pyi-doctor, Python and PyInstaller.

## Tested

pyi-doctor 2.3.3, PyInstaller 6.22.3. The table comes from runs under Wine 9: Windows Python 3.11 for the native builds, Linux with Python 3.13 for the cross builds. Not tested for this page: a Windows PC.

## Related

- [Build a Windows exe from macOS or Linux](01-windows-exe-from-mac-or-linux.md)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems.</sub>
