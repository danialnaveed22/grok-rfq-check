# Can Grok catch a tenfold error in a quote?

A buyer writes **قفازات عمل، ١٢ علبة، كل علبة ١٠ أزواج**. A draft quote says **12 pairs**. The number 12 appears in both documents. The buyer actually asked for **120 pairs**.

This small Arabic and English evaluation separates two jobs. Grok extracts the quantity, packing factors and unit from a request for quotation (RFQ). Python checks the numbers against the text, multiplies the factors and compares the result with a proposed offer. The model never sees the offer or the answer key.

## Why I built this

I run a safety equipment business in Saudi Arabia and build tools that help our team prepare quotations and check incoming purchase orders. Buyers switch between Arabic and English, sometimes in the same line. A number copied perfectly into the wrong unit can still leave a site short of supplies.

I want to know when a model should flag an incomplete request. Compare A and B below. Only one buyer gave enough information to calculate 1,800 masks. My next test is whether the same check works when a buyer corrects a pack size in a follow-up email.

## Replay a real Grok response in 30 seconds

**Grok Fast in web chat, 25 December 2026.** In one run on eight invented requests, all eight sets of factors and units matched the labels. The Python check flagged four offers for review and cleared none of the four expected holds. This small run tests the chat prompt. The API adapter has separate local tests with a simulated response.

The [saved answer](examples/grok-fast.json) contains the returned JSON with whitespace adjusted. To reproduce the score, download or clone this repository and run the first command below. The second prints the exact input for a fresh chat. Both run offline.

Python 3.10 or later, no packages to install.

```sh
python rfq.py --answer examples/grok-fast.json
python rfq.py --prompt
python -m unittest -v
```

Running `python rfq.py` without arguments uses hand-labelled examples. The table shows the expected decisions.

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
