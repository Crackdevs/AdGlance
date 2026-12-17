# AdGlance

**Can a shopper remember the offer after five seconds?** AdGlance helps an advertiser decide which headline to run before buying ad space. It shows the ad briefly, hides it, then asks what the viewer remembers. A publisher can recruit readers, and a completed response can trigger three payments on the Nervos Fiber devnet.

[Try the comparison](https://adglance.netlify.app/#compare) · [Watch the pitch (1:51)](https://adglance.netlify.app/#pitch) · [Watch the demo (2:47)](https://adglance.netlify.app/#demo) · [Inspect Fiber receipts](https://adglance.netlify.app/#receipts)

[![AdGlance homepage with the blue headphones used in the comparison](showcase/web/share.png)](https://adglance.netlify.app/)

## Try it in a browser

No account, wallet or installation required.

1. Open [Compare two ads](https://adglance.netlify.app/#compare). Choose **Just me**, or **Two people** to take turns on the same device. The first ad is chosen at random.
2. Select **Show first ad**. Keep the tab in focus for five seconds. When the ad disappears, enter the discount and its unit, then choose the qualifying purchase. It's fine to say you don't remember.
3. Select **Lock first answer**, then **Show second ad**. Answer again and choose **Compare answers**. Each correct detail earns one point. Compare both versions side by side or export the CSV.
4. Open the separate [campaign report](https://adglance.netlify.app/#report). Change one grade from **Missed** to **Clear**. Offer recall goes from 0% to 33%. Check the [receipts](https://adglance.netlify.app/#receipts) to see why changing a grade leaves the payments unchanged.

The comparison uses two prepared ads and stores answers in the current tab. Seeing one ad can help you remember the next. Use fresh viewers before drawing conclusions about an audience. For a private test with your own image, use [Test my ad](https://adglance.netlify.app/#new).

## Choose what to run

| Goal | Start here | What happens |
| --- | --- | --- |
| Run the public demo locally | `python -m http.server 8080 --bind 127.0.0.1 --directory showcase/web` | Open [localhost:8080](http://127.0.0.1:8080/). The static site includes both videos, practice tests and recorded evidence. |
| Create campaigns and collect responses | [Run the local dashboard](#run-the-local-dashboard) | The Python server stores studies in a private workspace. No transfers in unpaid mode. |
| Reproduce the nine transfers | [Windows Fiber setup](SETUP.md#seven-node-fiber-lab-on-windows) | An isolated CKB devnet and seven local Fiber nodes settle new test invoices. |
| Inspect the receipt contract | [CKB-VM instructions](contract/README.md) | The optional C script checks receipt arithmetic in a local VM. It cannot send funds. |

## Run the local dashboard

Install Python 3.10 or newer. Both web interfaces are prebuilt. From a terminal, clone the source and enter the repository.

```sh
git clone https://github.com/Crackdevs/AdGlance.git
cd AdGlance
```

**Windows** — double-click `Start-Local.cmd` or run `.\Start-Local.cmd` in PowerShell.

**Linux or macOS** — run the following command.

```sh
python3 -B backend/server.py --editor-only --port 8767 --data "$HOME/.local/share/adglance/unpaid"
```

1. Open [the dashboard](http://127.0.0.1:8767/). Select **New campaign**, then **Use the sample ad**. Set a goal of one response. Choose **Automatic matching** and **Unpaid pilot**, then launch.
2. In a **separate browser profile** on the same machine, open [Take tests](http://127.0.0.1:8767/#panel). Opt in, choose **Food & drink**, and complete the matching invitation. If nobody qualifies, the campaign waits. Check [Operations](http://127.0.0.1:8767/#operations) for delivery status.
3. In the original browser, open [My tests](http://127.0.0.1:8767/#tests). Score the reply against the brief, export the CSV or start a revision. Keep the owner cookies to retain access.
4. Press **Ctrl+C** in the dashboard terminal to stop it. For startup issues and the separate paid test modes, see [Setup](SETUP.md).

## How the reward works

The [demo at 1:51](https://adglance.netlify.app/#demo) shows a separate publisher campaign on a local Fiber devnet. Select **Fiber payments** under the video to jump there. One reader declined and moved zero. Three readers completed the test. Each completion triggered three distinct invoices.

| Receiver | One response | Three responses |
| --- | ---: | ---: |
| Reader | 0.70 | 2.10 |
| Publisher | 0.20 | 0.60 |
| AdGlance | 0.10 | 0.30 |
| **Total test CKB** | **1.00** | **3.00** |

The advertiser sees the answer after all three transfers reconcile. A missed offer earns the same reward as perfect recall. A decline earns nothing. The transfers settle separately, so an interrupted split can be partly paid. [Partner workflow and recovery](PARTNERS.md) explains how the application handles that case.

**What the evidence proves.** The [sanitized receipt file](showcase/web/AdGlance-Receipts.json) records nine successful payments, zero fees in that run and matching balance changes. The profiles, publisher and answers were scripted. The project operated every node. Test CKB has no cash value. The public site reads the saved record and cannot initiate a payment.

## For developers

| Path | Purpose |
| --- | --- |
| [src](src/) and [web](web/) | Local campaign dashboard source and runnable build |
| [backend](backend/) | Studies, matching, partner attribution, Fiber invoices and reconciliation |
| [showcase](showcase/) | Standalone public comparison, report, videos and receipt viewer |
| [contract](contract/) | CKB-VM receipt scripts, build instructions and fixtures |
| [tests](tests/) | JavaScript tests and browser workflows |
| [tools](tools/) | Windows launcher for the isolated Fiber lab |
| [credits](credits/) | Third-party licenses and font notices |

[Build and test both interfaces](SETUP.md#development-and-tests) · [Run a publisher campaign](PARTNERS.md) · [Review market assumptions](https://adglance.netlify.app/#pitch)

The public demo does not recruit a live panel. An operator must enroll readers before local matching can fill a campaign. Independent payout receivers, commercial billing and cross-market recruitment remain future work. A timed browser view cannot establish attention, unique identity or sales impact.
