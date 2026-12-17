# Public demo

This directory contains the same interface used at [adglance.netlify.app](https://adglance.netlify.app/). Serve the prebuilt files from the **repository root** with Python 3.10 or later.

```sh
python3 -m http.server 8080 --bind 127.0.0.1 --directory showcase/web
```

On Windows use `py -3` instead of `python3`. Open [the comparison](http://127.0.0.1:8080/#compare). Press **Ctrl+C** to stop.

| Route | What to check |
| --- | --- |
| [Compare two ads](https://adglance.netlify.app/#compare) | Two timed exposures, locked answers, side-by-side scoring and a CSV export |
| [Test my ad](https://adglance.netlify.app/#new) | Single-image practice with a local file |
| [Campaign report](https://adglance.netlify.app/#report) | Score scripted replies against a brief |
| [Fiber receipts](https://adglance.netlify.app/#receipts) | Inspect both sides of nine earlier devnet transfers |
| [Pitch](https://adglance.netlify.app/#pitch) and [demo](https://adglance.netlify.app/#demo) | Separate videos with chapters, English captions and downloads |

The public app keeps practice answers in the current tab. It cannot access nodes, create a paid campaign or send funds. The two-ad comparison and the recorded payment campaign are separate examples. For a working campaign server, use [the local dashboard](../README.md#run-the-local-dashboard).

The [evidence bundled into React](src/evidence.json) and [downloadable copy](web/AdGlance-Receipts.json) must agree. Run `python3 -B showcase/tests/check_receipts.py` from the repository root after replacing either. The test verifies internal consistency. It cannot independently query the private devnet.

See [build and browser checks](../SETUP.md#development-and-tests). The root [Netlify configuration](../netlify.toml) publishes only this directory's `web/` folder.
