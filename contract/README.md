# AdGlance receipt type script

## Batch verification

The separate RISC-V binary **batch** reads one output containing 1 to 500 contiguous 88-byte records. Payment hashes must be strictly increasing. A single pass detects duplicates within this batch. The 32-byte CKB data hash binds the script arguments to the entire ordered set. The records themselves still occupy 88 bytes each. Anyone can generate a consistent set. This local check cannot prove settlement, rule out reuse across separate batches or inspect a participant’s receiver.

Run `python3 -B contract/batches.py` with ckb-debugger 1.1.2 on PATH, or pass its full path with `--debugger`. The suite runs three valid synthetic batches and six invalid variants for each. The saved output is in batch-results.json. Setting ADGLANCE_DEBUGGER to a trusted absolute executable path before launching the server enables fresh executions in Scale demo. Neither the debugger nor its path is included in the archive.

Use `python3 -B contract/batches.py --receipts first.json second.json` for local receipts exported by the two-node demonstration. The participant-invoice path has sender-side evidence only and does not export a two-node receipt. No data is submitted.

Build the batch variant with the same Zig 0.13.0 toolchain.

~~~sh
zig cc -DAG_BATCH=1 -target riscv64-freestanding-none -mcpu=generic_rv64+m+c -mabi=lp64 -Os -nostdlib -fno-stack-protector -ffreestanding -Wl,-e,_start -T contract/link.ld -s contract/receipt.c -o contract/batch
~~~

## Single receipt verification

A completed paid response or cancelled Fiber reservation with confirmed balances can export a small JSON record through **Download receipt**. This folder supplies a CKB RISC-V type script for checking that record. No record is posted on chain. Unpaid responses never get a payment receipt.

## Run the script offline

Use Python 3.10+ and [ckb-debugger](https://github.com/nervosnetwork/ckb-standalone-debugger/releases/tag/v1.1.2) on PATH. From the project directory, run the fixture suite or check a saved receipt.

```sh
python3 contract/verify.py
python3 contract/verify.py --receipt /path/to/adglance-receipt.json
```

The 13 test cases use synthetic data. The debugger runs the compiled script on a local mock output cell and never signs, submits or queries a chain. The script's input contains a payment hash and channel amounts. It excludes the creative, answers, participant link, release secret and node credentials.

## What the check means

The script accepts a direct zero-fee transfer only if the owner node loses exactly 100,000,000 shannons and the participant node gains exactly that amount. A failed payment with a cancelled or expired invoice must leave both balances unchanged. The script rejects missing hashes, arithmetic wraparound, malformed lengths, conflicting status flags, multiple outputs for the same group and a receipt whose data hash differs from its type arguments. Destruction of an existing cell remains subject to its lock.

The 88-byte MLR1 record starts with the four magic bytes, then four one-byte fields for response state, payer state, invoice state and devnet tag. A 32-byte payment hash follows. The six unsigned little-endian 64-bit integers hold the amount, fee, owner balances before and after, and participant balances before and after. The 32-byte type arguments are the CKB-personalized BLAKE2b hash of the complete record. The Python adapter maps the JSON labels to integer codes.

This is an internal consistency check. Anyone can construct a consistent record. Authenticating it requires independent evidence from the two Fiber nodes. The app does that reconciliation in the live settlement path. Fiber uses its own [funding and commitment scripts](https://github.com/nervosnetwork/fiber-scripts). This optional verifier cannot move funds, authenticate the issuer or judge an answer.

## Reproduce the binary

Built with Zig 0.13.0. The [CKB syscall definitions](https://github.com/nervosnetwork/ckb-c-stdlib/blob/master/ckb_consts.h) are the reference for cell data and script reads.

```sh
zig cc -target riscv64-freestanding-none -mcpu=generic_rv64+m+c -mabi=lp64 -Os -nostdlib -fno-stack-protector -ffreestanding -Wl,-e,_start -T contract/link.ld -s contract/receipt.c -o contract/receipt
python3 contract/verify.py
```
