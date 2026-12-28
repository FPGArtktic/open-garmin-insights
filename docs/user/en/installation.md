# Installing the application

There are two ways to install, and you only need one of them. Both give you the
same application.

> **Way 2 does not work yet.** The project is not on PyPI, so for now the
> ready-made file is the way to install it.

## Which one should I choose?

| | The ready-made file | The command |
|---|---|---|
| You need to install anything first | No | Yes, one tool |
| Updating | Download the new file | One command |
| Good if | You have never used a terminal | You are comfortable with one |

## Way 1: the ready-made file

1. Open the project's Releases page in your browser: `github.com/FPGArtktic/open-garmin-insights/releases`.
2. Download the file for your system: `open-garmin-insights-Windows-X64.exe` for
   Windows, `open-garmin-insights-Linux-X64` for Linux.
3. **On Linux only**, allow the file to run, because a downloaded file is not
   allowed to by default. Right-click it in your file manager, choose
   **Properties**, and on the **Permissions** tab tick the option that lets it
   run as a program.
4. Double-click it.

   On Linux, if your file manager does not start it, open a terminal in the
   folder where the file is and type `./open-garmin-insights-Linux-X64`.

**On Windows you will see a blue warning** that says "Windows protected your
PC". This happens to every program that has not paid for a certificate, and this
one has not. Click **More info**, then **Run anyway**.

## Way 2: the command

1. Install `uv`, a small tool that installs Python programs.
2. Open a terminal and type:

   ```
   uv tool install open-garmin-insights
   ```

3. Then start it with:

   ```
   open-garmin-insights
   ```

## Checking that it worked

Your web browser opens at an address beginning `http://127.0.0.1:`. That address
means "this computer and nothing else": the application is not reachable from the
internet or from another machine on your network.

If the browser does not open by itself, the terminal prints the address, and you
can copy it into your browser.

## Where your data is kept

See [Your privacy](privacy.md) for the exact folders. Nothing is stored beside
the application file itself, so moving or deleting that file never deletes your
data.
