# AdGlance Partners

A publisher can host one signup card for future ad tests. A reader chooses whether to join and which topics match their recent activity. The business launches a campaign without sending invitations. A publisher earns credit when one of its readers completes a paid partner test, even if the reader misses the offer.

## Try the live split

Use the [seven-node launcher](SETUP.md). On [Partners](http://127.0.0.1:8767/#partners), choose **Split 3 test CKB** once. Each run sends three disposable test CKB in total. Wait for nine confirmed invoices. Choose **Reader 1**, **Reader 2** or **Reader 3** to inspect both ends of that response’s three payments. Choose **Save evidence** to export the most recent verified run.

The Lunch Club is a fictional publisher. The isolated run starts with zero members, checks that only a broad category appears on the card and excludes a matching member who joined without attribution. One scripted reader declines. Three other profiles reserve together, view the same ad and submit independently. The server replays all three answers and checks for zero additional movement. It compares both ends of all five payout channels and checks the untouched control channel.

The built-in walkthrough uses the same campaign, placement, invitation, answer, settlement and report code as the application. It has a separate database. Its test profiles and credits stay out of **My placements**. The live browser check below uses five isolated Chrome profiles (business, publisher and three readers) to exercise the actual buttons.

## Use your own campaign

1. **Publisher** · Open [My placements](http://127.0.0.1:8767/#partners/manage). Enter a short publication name and click **Create placement**. The card exposes the publisher name and may show a category in demand. It hides the advertiser, creative, filters, audience counts and answers. The card updates when reloaded.
2. **Business** · In another local browser profile, [launch a partner test](http://127.0.0.1:8767/#new/partners). Choose the sample ad or upload your own creative and brief. Keep **Use the partner network** checked. A split campaign supports one to three paid answers on this seven-node setup. An unpaid partner pilot can collect 1–100 answers. A campaign can wait for new members.
3. **Reader** · For a controlled demo, open the publisher’s **Copy card address** in a third local browser profile. The business has no link to distribute. Choose **Join the panel**, confirm age and attribution, and select matching interests. To test the sample, select **Food & drink** and opt into devnet tests. Accept the invitation, view the ad once and answer both questions. Repeat with two more fresh browser profiles for a three-answer campaign. Declining or letting a reservation expire pays nothing.
4. **Review** · Open the business report to see the response and receipts. The publisher sees aggregate membership, completions and credits and can export its own statement. Only the business sees the answer. Unpaid completions add zero credits. Pause a placement to stop new signups and matching through that card. Existing reservations can finish.

Membership is browser-based. Attribution is attached once, with explicit consent, when a new member signs up. An existing member cannot change it by visiting another card. A publisher cannot refer its own browser profile. Leaving the panel removes the profile and current attribution. Previously settled responses and accounting records remain. A card can be copied. These checks cannot establish a person's identity or prove membership in an external community.

The default card embeds only on the local site. The optional separate HTTPS participant gateway can restrict framing to a single configured publisher origin for unpaid studies. The seven-node lab cannot enable that gateway. No external site, publisher or volunteer is connected to the local demo.

## What Fiber does

| Role | Test CKB | Shannons |
| --- | ---: | ---: |
| Participant | 0.70 | 70,000,000 |
| Referring publisher | 0.20 | 20,000,000 |
| AdGlance | 0.10 | 10,000,000 |

For three completed responses, the sender spends 3.00 test CKB. Readers receive 2.10 in total, the publisher receives 0.60 and AdGlance receives 0.30. Seven nodes cover the sender, one control receiver, three readers and two service receivers. The operator controls every node. One shared publisher receiver collects the credits, attributed separately to each placement. The platform amount demonstrates the proposed allocation. Test CKB has no monetary value. No external publisher wallet, cash withdrawal, advertiser billing or escrow is provided.

A reservation needs a free reader channel that has not already paid another reader in this campaign, plus three distinct signed native Fibd invoices. All three reader payments can run concurrently. Payments to a shared destination queue until the previous payment on that channel is reconciled. This keeps every before-and-after balance tied to one invoice. The server checks exact integer amounts, receiver identity, expiry, liquidity and a zero-fee route. The participant payment must settle before the publisher payment, then the platform payment. The sender and receiver must agree on the channel and balances. Each receipt requires a successful sender payment, a paid receiver invoice and exact balance changes. Only then does the business see the answer. Grades have no effect on the split. Standard automatic campaigns keep their original full 1 test CKB participant payout.

The three transfers within each response are sequential and can settle partially. Each send intent is saved before the RPC. An unknown result is checked by its original payment hash and can remain pending. A confirmed failed payment with zero balance movement or an unused expiring invoice can be replaced once. A confirmed share never needs resending. An interrupted demo is locked for reconciliation. Keep the original runtime, do not delete the pending marker, and check the original invoices and balances before any new run.

## Repeat the checks

Use the Python environment described in [SETUP.md](SETUP.md). Keep the output outside the project.

~~~sh
python -B backend/test_partners.py -v
python -B tests/partners.py ../partner-checks --unpaid
~~~

The first command runs isolated fixtures. The second uses real browser interactions without any payments. For the paid browser check, set ADGLANCE_RUNTIME to the dedicated Windows runtime with all seven nodes running, wait until all other payment tests are idle, and run the following once.

~~~sh
python -B tests/partners.py ../partner-checks
~~~

This last check uses a temporary dashboard and five browser profiles, sends 3 test CKB on the dedicated devnet and checks the publisher statement, all nine paid invoices and balances. Keep browser screenshots private. The JSON report excludes invoice addresses, keys, member IDs, campaign IDs and invitation links.

## What remains to prove

A commercial pilot needs a consenting publisher, independent receiver onboarding, dedicated routing capacity, abuse prevention and measured cost per eligible answer. The local application demonstrates attribution and settlement on an operator-controlled devnet. It offers no evidence of external adoption, sales or repeat customer demand.
