# Can Grok catch a tenfold error in a quote?

A buyer writes **قفازات عمل، ١٢ علبة، كل علبة ١٠ أزواج**. A draft quote says **12 pairs**. The number 12 appears in both documents. The buyer actually asked for **120 pairs**.

This small Arabic and English evaluation separates two jobs. Grok extracts the quantity, packing factors and unit from a request for quotation (RFQ). Python checks the numbers against the text, multiplies the factors and compares the result with a proposed offer. The model never sees the offer or the answer key.

## Try it in 30 seconds

Python 3.10 or later, no packages to install.

```sh
python rfq.py
python -m unittest -v
```

The default run uses hand-labelled examples. These are expected decisions, **not measured model performance**.

| Case | What the buyer wrote | Draft offer | Expected check |
| --- | --- | --- | --- |
| A | ٣ كراتين، كل كرتون ١٢ علبة، كل علبة ٥٠ قطعة | 1,800 pieces | Match, 3 × 12 × 50 |
| B | 3 cartons of 12 boxes, pack size pending | 1,800 pieces | Hold, missing pack size |
| C | ١٢ علبة، كل علبة ١٠ أزواج | 12 pairs | Hold, short by 108 pairs |
| D | 120 pieces of work gloves | 60 pairs | Hold, confirm selling unit |
| E | نظارات حماية ٢٤ pcs | 24 pieces | Match |
| F | Size 42 boots, 8 pairs | 8 pairs | Match, 42 is a size |
| G | سترات عاكسة مقاس XL، الكمية لاحقاً | 10 pieces | Hold, quantity pending |
| H | 4 boxes of 25 pairs | 100 pairs | Match |

## Run the model

Set `XAI_API_KEY` privately in your environment, then run `python rfq.py --live`. This sends the eight synthetic lines in one billable [Grok Responses API](https://docs.grok.com/developers/model-capabilities/text/comparison) call with [structured output](https://docs.grok.com/developers/model-capabilities/text/structured-outputs). The default model is `grok-4.7`. Set `GROK_MODEL` to compare another compatible model. The program requests `store: false` and never writes the key or response to disk.

For a manual comparison, run `python rfq.py --prompt`, paste that output into Grok chat and save just the returned JSON as `answer.json`. Run `python rfq.py --answer answer.json` to score it locally.

## What counts as a failure?

- **Exact extraction** requires the right factors in order and the correct base unit. A zero represents missing information.
- **Incorrectly cleared holds** count requests that should have been flagged but passed the quantity check. This is the error I care about most.
- A missing or repeated line ID, invalid count or incomplete API response stops the run. An extraction mismatch gives exit code 1. Invalid input gives exit code 2.

A match only covers quantity and unit. Checking that numbers exist in the source cannot prove that the model interpreted them correctly. A reviewer still checks product specifications, prices and availability. The demo cannot send a quotation or write to a business system.

All examples are invented. The ten local tests include a simulated API response. Eight examples demonstrate failure modes and are too few to estimate field accuracy.
