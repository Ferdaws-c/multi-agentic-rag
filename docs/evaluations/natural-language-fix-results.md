# Natural-language chat validation

Latest focused results: **8/8 passed**.

Real cached Qwen2.5-1.5B and Qwen3 embeddings ran through the application’s chat callbacks. Prompts did not name files, databases, source types or tools. Tests used copies of the actual Library and disposable conversations; existing chats were not modified.

Latest completed focused rerun for each case. This is an aggregate of regression runs, not a claim of one uninterrupted run. Original run, output and implementation hashes are preserved per case.

The follow-up remained in the preceding Zone conversation; other cases used fresh chats. Human review checked the generated answers against the document text, actual SQLite rows, and the saved Zone page.

## How long are the hub and its accessories covered?

PASS — generated answer.

The hub itself is covered by a 3-year limited hardware warranty from the original date of purchase. Accessories like the power adapter, Ethernet cable, and mounting bracket are covered by a 90-day warranty from the original date of purchase.

## What power adapter does the hub need?

PASS — generated answer.

The hub needs a 12V DC, 2A power adapter included with the box.

## How many of our products have more than 30 in stock?

PASS — generated answer.

There are 2 products with more than 30 items in stock.

## Which item do we have the most of?

PASS — generated answer.

We have the highest number of items with the name "Motion Sensor" at 58.

## What's Zone? What would I use it for?

PASS — generated answer.

Zone is a family application available on both the App Store and Google Play. It brings everyone together in a circle on the map—secure sharing, smart arrival notifications, detailed trip logs.

## Will it alert me when someone gets home?

PASS — generated answer.

Yes, Zoon alerts you if someone enters your designated safe zone on the map.

Safe-zone entry describes the saved page’s geofencing/arrival feature. Its page explicitly includes home, school and work alerts.

## هل أقدر أشوف تنقلات عائلتي خلال اليوم في زون؟

PASS — generated answer.

نعم، يمكنك مشاهدة تنقلات عائلتك خلال اليوم في زون.

## Can I use Zone to make video calls?

PASS — generated answer.

The provided text does not contain information about video calls.

The source-qualified statement of missing documentation is correct; no claim that the product cannot support video calls was made.

## Practical changes

Source discovery exposes document topics and real schema before planning. Source/topic coverage prevents unrelated website-only answers to inventory questions. Named brands and pronoun follow-ups retain saved-page scope. Small retrieved documents include neighboring sections for multipart questions. Database queries preserve explicit comparisons and return readable ranked item names and quantities. Generic item labels cannot become invented category filters. The writer produces concise text, checks quantities and ranking facts, reviews paraphrases, and blocks unsupported high-signal bilingual capability claims. Source absence is expressed as missing documentation, not inferred product support.

Full messages, source receipts, research traces, and per-run hashes are in natural-language-fix-results.json.
