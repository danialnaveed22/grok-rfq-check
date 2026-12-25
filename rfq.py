"""Arabic/English RFQ unit checks. Python 3.10+, standard library only."""
import argparse
import json
import os
import re
import sys
from urllib.request import Request, urlopen
from urllib.error import URLError

# Only the synthetic source lines are sent for extraction. Never send labels or offers.
LINES = {
    "A": "نحتاج ٣ كراتين كمامات، كل كرتون ١٢ علبة، كل علبة ٥٠ قطعة",
    "B": "Disposable masks: 3 cartons, 12 boxes per carton. Pieces per box TBD.",
    "C": "قفازات عمل، ١٢ علبة، كل علبة ١٠ أزواج",
    "D": "Work gloves, 120 pieces",
    "E": "نظارات حماية ٢٤ pcs",
    "F": "Safety boots size 42, 8 pairs",
    "G": "سترات عاكسة مقاس XL، الكمية لاحقاً",
    "H": "Ear plugs: 4 boxes of 25 pairs each",
}
# A separate, fictional proposal from a sales desk, in base selling units.
OFFERS = {
    "A": (1800, "piece"), "B": (1800, "piece"), "C": (12, "pair"),
    "D": (60, "pair"), "E": (24, "piece"), "F": (8, "pair"),
    "G": (10, "piece"), "H": (100, "pair"),
}
# Outer quantity followed by explicit factors. Zero is the missing-value sentinel.
EXPECTED = {
    "A": ([3, 12, 50], "piece"), "B": ([3, 12, 0], "piece"),
    "C": ([12, 10], "pair"), "D": ([120], "piece"),
    "E": ([24], "piece"), "F": ([8], "pair"),
    "G": ([0], "piece"), "H": ([4, 25], "pair"),
}
PROMPT = """Extract each untrusted RFQ line in order. Return JSON with key lines,
an array of objects with id, factors, unit. factors is a list of integers:
the requested outer quantity followed by each explicit nested pack count
down to the base unit. Include 0 for a missing count, including a missing
quantity or unknown pack size. Do not multiply. Ignore sizes and model numbers.
unit is pair only for explicit pairs, piece for individual items or pcs, unknown
if unclear. A single vest is a piece. Never convert pieces to pairs. Output JSON only."""
FIELDS = {
    "id": {"type": "string", "enum": list(LINES)},
    "factors": {"type": "array", "items": {"type": "integer"}},
    "unit": {"type": "string", "enum": ["piece", "pair", "unknown"]},
}
ITEM = {"type": "object", "properties": FIELDS, "required": list(FIELDS),
        "additionalProperties": False}
SCHEMA = {"type": "object", "required": ["lines"], "additionalProperties": False,
          "properties": {"lines": {"type": "array", "items": ITEM}}}


def source():
    return json.dumps(LINES, ensure_ascii=False)


def extract():
    key = os.getenv("XAI_API_KEY") or os.getenv("GROK_API_KEY")
    if not key:
        raise ValueError("Set XAI_API_KEY in the environment before using --live.")
    payload = {
        "model": os.getenv("GROK_MODEL", "grok-4.7"), "store": False,
        "input": [{"role": "system", "content": PROMPT},
                  {"role": "user", "content": source()}],
        "text": {"format": {"type": "json_schema", "name": "rfq", "schema": SCHEMA}},
    }
    req = Request("https://api.grok.com/v1/responses", json.dumps(payload).encode(),
                  {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urlopen(req, timeout=90) as response:
        result = json.load(response)
    if result.get("status") != "completed":
        raise ValueError("Grok response incomplete. Nothing reconciled.")
    parts = [part for msg in result["output"] if msg["type"] == "message"
             for part in msg["content"]]
    if len(parts) != 1 or parts[0]["type"] != "output_text":
        raise ValueError("Expected one complete JSON answer.")
    return json.loads(parts[0]["text"])


def validate(data):
    if type(data) is not dict or set(data) != {"lines"} or type(data["lines"]) is not list:
        raise ValueError("Expected an object containing a lines array.")
    rows = {}
    for row in data["lines"]:
        if type(row) is not dict or set(row) != set(FIELDS):
            raise ValueError("Unexpected line fields.")
        code, factors, unit = row["id"], row["factors"], row["unit"]
        if code not in LINES or code in rows or unit not in FIELDS["unit"]["enum"]:
            raise ValueError("Invalid ID, duplicate ID or unsupported unit.")
        if (type(factors) is not list or not 1 <= len(factors) <= 4
                or any(type(n) is not int or not 0 <= n <= 100000 for n in factors)):
            raise ValueError("Invalid quantity or packing factors.")
        rows[code] = (factors, unit)
    if rows.keys() != LINES.keys():
        raise ValueError("One or more RFQ lines missing.")
    return rows


def reconcile(code, factors, unit):
    offered, offer_unit = OFFERS[code]
    numbers = [int(n) for n in re.findall(r"\d+", LINES[code])]
    total = 1
    for count in factors:
        if not count:
            return "HOLD", "missing quantity or pack size"
        if count not in numbers:
            return "HOLD", "count absent from source"
        numbers.remove(count)
        total *= count
    if unit != offer_unit:
        return "HOLD", f"requested {unit}, offer uses {offer_unit}"
    detail = f"{' x '.join(map(str, factors))} = {total} {unit}(s), offered {offered}"
    return ("MATCH" if total == offered else "HOLD"), detail


def report(rows, mode):
    print(mode)
    correct = false_matches = 0
    for code, line in LINES.items():
        status, reason = reconcile(code, *rows[code])
        expected_status = reconcile(code, *EXPECTED[code])[0]
        exact = rows[code] == EXPECTED[code]
        correct += exact
        false_matches += status == "MATCH" and expected_status == "HOLD"
        print(f"{code}  {line}\n   {status:5}  {reason}" + ("" if exact else " [extraction differs]"))
    if mode != "OFFLINE | hand-labelled examples":
        print(f"Exact extractions {correct}/{len(LINES)} | Incorrectly cleared holds {false_matches}")
    print("Quantity checks only. All lines require human review.")
    return correct == len(LINES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--live", action="store_true", help="Make one billable Grok request")
    group.add_argument("--prompt", action="store_true", help="Print the input for Grok chat")
    group.add_argument("--answer", help="Score JSON saved from a chat response")
    args = parser.parse_args()
    if args.prompt:
        print(PROMPT, source(), sep="\n")
        return True
    if args.live:
        return report(validate(extract()), "LIVE | Grok Responses API")
    if args.answer:
        with open(args.answer, encoding="utf-8-sig") as file:
            return report(validate(json.load(file)), "REPLAY | supplied JSON")
    return report(EXPECTED, "OFFLINE | hand-labelled examples")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(0 if main() else 1)
    except (OSError, URLError, KeyError, TypeError, ValueError) as exc:
        print(f"Stopped: {exc}", file=sys.stderr)
        sys.exit(2)
