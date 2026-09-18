# Install and run Passage

Passage runs a local Python server and serves a compiled React interface. Jev inference happens through TypeSafe's API. Read [LICENSE](../LICENSE) before use; the public repository permits only the evaluation described there without a separate agreement.

## Requirements

- Python **3.12** is the tested baseline. The project declares Python `>=3.12`, but newer interpreters may not have compatible wheels for every locked dependency.
- Node.js **22** and npm are the tested frontend build baseline.
- Git, internet access for installation, and an authorized TypeSafe/Jev key for live analysis.
- The English spaCy model included in `requirements.lock`.

The repository has no bundled key, Python environment, `node_modules`, or compiled interface. A fresh clone needs installation and a frontend build. It does not need a database, OpenAI key, or another LLM account.

## macOS quick setup

```sh
git clone https://github.com/AustinAWay/Working-Memory-Jev.git
cd Working-Memory-Jev
./Setup.command
cp .env.example .env
chmod 600 .env
```

Edit `.env` using a local editor and replace the placeholder. Then open `Start.command` or run:

```sh
./Start.command
```

The setup script uses `uv` if available, otherwise `python3`. It installs the pinned packages into `.venv`. It builds the frontend only when `web/dist/index.html` is missing. It does not create credentials or configure provider billing.

If macOS prevents opening a downloaded command file, use the terminal commands from the cloned repository after reviewing the scripts. Do not disable system-wide security settings to launch it.

## Manual setup on macOS or Linux

From the repository root, with `python3` selecting Python 3.12:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
cd web
npm ci
npm run build
cd ..
cp .env.example .env
chmod 600 .env
```

Edit `.env`, then launch:

```sh
.venv/bin/python run.py --no-browser
```

Open `http://127.0.0.1:8765`. Omit `--no-browser` to ask the launcher to open a browser. Keep the terminal running; Control-C stops the app. The `.command` launchers require zsh, so the manual commands are the portable path.

## Windows PowerShell

The macOS `.command` files do not run on Windows. The equivalent manual procedure is:

```powershell
git clone https://github.com/AustinAWay/Working-Memory-Jev.git
Set-Location Working-Memory-Jev
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
Set-Location web
npm ci
npm run build
Set-Location ..
Copy-Item .env.example .env
```

Edit `.env` locally, limit its filesystem access to your account, then run:

```powershell
.\.venv\Scripts\python.exe run.py --no-browser
```

These are the equivalent commands for the cross-platform Python/Node components; the publication was verified on macOS, not on Windows. Dependency wheel availability and local PowerShell/npm configuration can differ. No environment activation is required when using the explicit Python path above.

## Configure the API key privately

The template contains one placeholder:

```dotenv
TYPESAFE_API_KEY=replace_with_your_typesafe_key
```

Do not leave that placeholder as the configured value. The health check only checks for a nonempty value; it does not authenticate it. Never put the real key in source code, the README, a `VITE_` variable, or the browser. Do not paste it into shell commands that will be saved in history. The app does not require a browser-side key entry field.

Configuration is loaded once when the server starts, without overriding already defined environment variables. The precedence is:

1. An existing `TYPESAFE_API_KEY` in the server process environment.
2. Values in the file selected by `PASSAGE_CONFIG_FILE`; if that variable is unset, a legacy private file at `../../work/passage.env` relative to the repository root is checked instead.
3. `.env` in the repository root, which fills only values still unset.

The legacy location supports the original local installation and is not part of this repository. An ordinary fresh clone normally has no such file. To avoid depending on that fallback, select a private file explicitly. For example, create a file outside the repository using an editor, set owner-only permissions, and launch with its path (not its contents):

```sh
PASSAGE_CONFIG_FILE=/absolute/path/to/private/passage.env .venv/bin/python run.py
```

Use an actual path you control. A selected file does not override an already defined process variable. Restart the server after changing any key or configuration file. Keep exports and credentials outside the source tree; Git ignore rules protect only against ordinary accidental staging.

## Verify startup without a paid request

Visit `http://127.0.0.1:8765/api/health`, or run:

```sh
curl --fail --silent http://127.0.0.1:8765/api/health
```

The response reports `app: "passage"`, `key_configured`, `parser_ready`, and the selected Jev model. Readiness does **not** prove the key works, confirm provider billing status, or make an inference request.

For a deliberate live check, enter an authored short passage in the UI and select **Check**. Open **More → Analysis details** to inspect reported requests and usage. The app's estimates are derived from Jev grouping and relationship choices; no separate numeric score endpoint is used. Missing usage is unavailable, not proof that a request was free. See the [API reference](api.md) and [troubleshooting](troubleshooting.md).

## Update the local checkout

Stop the server before updating. Preserve your private configuration outside version control. Review repository changes and your local changes before pulling. For a checkout with no conflicting local modifications:

```sh
git pull --ff-only
.venv/bin/python -m pip install -r requirements.lock
cd web
npm ci
npm run build
cd ..
.venv/bin/python run.py
```

The explicit build matters: `Setup.command` skips it if an older built index exists. A running backend does not reload automatically. The launcher detects a Passage instance already on port 8765 and opens it, so stop an old process before expecting updated backend behavior.

The server is intended for loopback use. Exposing it on a network needs a separate deployment design with authentication and data protections; changing only its bind address is insufficient. See [security](../SECURITY.md).
