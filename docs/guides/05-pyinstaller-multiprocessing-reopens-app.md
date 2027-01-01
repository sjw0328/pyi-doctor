# PyInstaller exe opens the app again when multiprocessing starts

In a frozen exe, a `multiprocessing` child process can start the whole app again instead of only its own work. pyi-doctor adds a small runtime hook during the build to prevent this.

## What pyi-doctor does

- Every build adds a runtime hook for `multiprocessing`.
- The hook is meant to stop a child process from starting a second copy of the app, with or without `freeze_support()` in your app.
- The hook also covers a child process started by a library.

You do not need to call `freeze_support()` to use the hook. Keep your startup code under `if __name__ == "__main__":`. Code outside that block runs again in each child process, as it does in normal Python with the `spawn` start method.

## Steps

```bash
pyi-doctor build
```

Then start the exe on a Windows PC and check that only one app window opens and that the child processes run.

If a duplicate window still appears, collect a minimal example that reproduces it and open an issue in the pyi-doctor repository. Include the pyi-doctor version, the Python version and the PyInstaller version.

## Verified here

- Environment: Linux, pyi-doctor 2.3.3.
- Sample: a `multiprocessing.Pool` with two workers, `spawn` start method, no `freeze_support()` call, and a `print` line outside the `__main__` block.
- Result: the exe printed the pool result once and exited. The line outside the block was printed three times (the main process and two workers).
- Not verified: Windows.

pyi-doctor is rule-based and may miss problems. The software is provided "AS IS" under the MIT License.
