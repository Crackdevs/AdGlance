# Running and testing AdGlance

[Overview](README.md) · [Local dashboard](README.md#run-the-local-dashboard) · [Windows Fiber](#seven-node-fiber-lab-on-windows) · [Linux and WSL](#linux-and-wsl) · [Tests](#development-and-tests) · [Recovery](#recovery)

Run commands from the repository root. Pick one dashboard mode at a time. The static showcase on port 8080 can run alongside any of them.

| Mode | Launcher | Payments |
| --- | --- | --- |
| Local dashboard | `Start-Local.cmd` or the [Python command](README.md#run-the-local-dashboard) | Unpaid. Best first run. |
| Windows x64 | `Start-Fiber-Windows.cmd` | Seven-node devnet for the three-reader partner split and standard reader rewards |
| Linux or Ubuntu on WSL2 | `bash start.sh` | Two local nodes for the single-receiver path |
| Public demo | [Hosted](https://adglance.netlify.app/) or [local static files](showcase/README.md) | Practice and recorded receipts only |

## Seven-node Fiber lab on Windows

Use a Windows x64 machine with Python 3.10+, Node.js 22+ and npm. A standard Windows Node installation includes npm beside Node. The first startup needs internet access to download pinned development tools. You do not need a wallet, mainnet funds, an API key or WSL.

1. Open PowerShell in the repository root. Check the tools and run the install check.

   ```powershell
   python --version
   node --version
   npm.cmd --version
   .\Start-Fiber-Windows.cmd --check
   ```

   If your Python installation uses the Windows launcher, use `py -3` for the Python commands. The check prepares the tool cache. It does not start the chain.

2. Run the following and leave the terminal open.

   ```powershell
   .\Start-Fiber-Windows.cmd
   ```

   The launcher uses OffCKB 0.5.1, CKB 0.208.0 and Fiber 0.9.0. It verifies the downloaded archives, starts a private devnet and miner, then prepares six channels. The first run can take several minutes. Wait for the dashboard to start.

3. Open [Partners](http://127.0.0.1:8767/#partners/evidence). Select **Split 3 test CKB** once and wait for completion. The test runs a scripted campaign with one decline and three completed replies. Click each reader to inspect the three transfers. Choose **Save evidence** to download the result.

4. Check for nine distinct paid invoices, matched debits and credits, and zero movement on the decline. The three reader receivers gain 2.10 test CKB in total, the publisher gains 0.60 and AdGlance gains 0.30. The control channel stays unchanged. A previous recorded example does not establish that your run succeeded.

5. Wait for all transfers to settle. Press **Ctrl+C** in the launcher terminal. This stops the dashboard and its own OffCKB daemon. See [recovery](#recovery) if the command window was closed.

The sender, control, three readers, publisher and platform are all local nodes. These transactions use test CKB with no cash value. For a manual campaign, publisher placement or browser-driven paid test, see [Partners](PARTNERS.md).

### Private data

- Windows unpaid studies use `%LOCALAPPDATA%\AdGlance\Studies`.
- The Windows Fiber runtime defaults to `%LOCALAPPDATA%\AdGlance\FiveNodes`. The older directory name is retained for existing installations. It now holds the seven-node lab. To isolate a new run, set `$env:ADGLANCE_RUNTIME` to a dedicated absolute path outside this checkout **before** launching. Use the same setting when attaching or stopping.
- Keep the database, node files, browser profiles, keys, invoices and review URLs private. Never serve the repository root over HTTP. Only `showcase/web` is meant to be publicly hosted.

## Linux and WSL

For the two-node mode, use Linux Node.js 22+, npm and Python 3.10+. On Windows, `wsl --list --verbose` should show the intended Ubuntu distribution running WSL version 2. Open that distribution in the checkout directory. `Start-Windows.cmd` runs the same script in the default WSL distribution.

```sh
node --version
npm --version
python3 --version
bash start.sh --check
bash start.sh
```

The check validates the environment and ports. The launch downloads OffCKB on first use, opens a local channel and starts [the dashboard](http://127.0.0.1:8767/). Runtime files live under `$HOME/.local/share/adglance`. Use **Ctrl+C** in that terminal once transfers finish.

The optional `bash start.sh --participant-rewards` mode requires a compatible participant-provided devnet invoice and route. It does not create the additional Windows publisher and platform receivers. Use the Windows launcher to reproduce the recorded 70/20/10 settlement.

## Development and tests

Running the prebuilt dashboard needs only Python. To rebuild both interfaces, use Linux with Node.js 22+ and npm. The application server uses the Python standard library.

```sh
npm ci
npm test
npm run build
npm --prefix showcase ci
npm --prefix showcase test
npm --prefix showcase run build
python3 -B -m unittest discover -s backend
python3 -B showcase/tests/check_receipts.py
```

The first build updates `web/studio.js` and `web/studio.css`. The second updates the corresponding files in `showcase/web`. Include the rebuilt assets when changing the frontend. The two sets of JavaScript tests cover campaign metrics, payout accounting and comparison scoring. Python fixtures run without a live chain.

For CKB-VM checks, install ckb-debugger 1.1.2 and follow [the contract guide](contract/README.md). The script checks receipt data offline. Fiber settles payments independently of that verifier.

### Browser checks without payments

Use a separate environment. The following commands use Linux paths. On Windows, replace `python3` with `py -3` and `.venv/bin/python` with `.venv\Scripts\python.exe`.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install playwright
.venv/bin/python -m playwright install chromium
.venv/bin/python -B showcase/tests/browser.py
.venv/bin/python -B tests/refinement.py ../adglance-review
.venv/bin/python -B tests/partners.py ../adglance-partners --unpaid
```

If using an existing Chrome installation, set `ADGLANCE_CHROMIUM` to the executable path instead of installing Chromium. Keep test output outside the checkout. The partner browser test **without** `--unpaid` can spend devnet balances. Run only one paid test at a time.

### Optional participant access

`Start-WiFi.cmd` starts the unpaid dashboard and asks for the computer's private Wi-Fi address. Only use it on a trusted local network. The temporary enrollment URL is sensitive. The seven-node payment launcher does not enable this mode. The separate `tests/intake.py` test uses OpenSSL, a temporary certificate and two loopback origins for the participant gateway.

## Recovery

| Symptom | Action |
| --- | --- |
| Port 8767 is busy | Close your own previous AdGlance launcher after its work completes. For an unpaid dashboard you can instead change `--port` in the Python command. |
| A node port is occupied | Leave unrelated chains alone. Use an isolated machine or wait for the owning service to finish. Windows checks ports 8114, 8115, 18114, 28114, 21714–21720 and 8344–8350. |
| The Windows dashboard is closed but its dedicated nodes are running | From the original runtime, use `.\Start-Fiber-Windows.cmd --attach`. To stop an idle daemon, use `.\Start-Fiber-Windows.cmd --stop`. On Linux, use `bash start.sh --stop` for the matching isolated daemon. |
| No invitations appear | Verify the participant opted in, matches the filters and used the correct publisher placement. Use separate owner and reader browser profiles. |
| A payment is pending or uncertain | Keep the original database, channel state and pending marker. Reconcile the original invoices on the original nodes. Do not delete state, run a second batch or create a replacement for an uncertain send. |
| The dashboard shows no prior studies | Return to the original browser profile and data directory. Private and normal browsing sessions have different cookies. |
