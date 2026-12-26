# Validation and language update — 25 December 2026

Apply this update to the existing SmartSupport_AI folder. Keep runtime/, .venv/, data/ and any private secrets.

New checks:
- selected order ID compared with explicit order references in the complaint;
- named original product and optional structured product field checked against the fictional order catalogue;
- known product mismatches or uncertain explicit product claims block policy approval and produce a clarification response, not a refund;
- a wrong-item-delivered complaint may legitimately name a different *received* product: compare the original purchase instead;
- missing/unclear information displays Pending verification, not an unconditional policy denial;
- a critical refund node revalidates claim information prior to any simulated payment;
- live LLM prompt explicitly supports multilingual input, Roman Urdu and typos when the configured model supports them;
- conservative offline classification covers common English misspellings and a limited set of Roman Urdu phrases. It is not universal natural-language understanding; use a configured model for broader multilingual reasoning.

Test results: **32 passed, 1 non-failing third-party deprecation warning**. Tests include the exact screenshot complaint "i purchesed i phone i want my money back" against order 1001, wrong-ID conflict, damaged mismatched item, explicit claimed product, valid wrong-item delivery, Roman Urdu and spelling examples, GUI product mismatch. The existing late-refund test was corrected to use the speaker belonging to order 1002 instead of a headphones complaint; the latter now correctly fails validation.

Release limitations: actual provider inference is unverified without configured credentials; catalog validation is conservative and uses aliases for known categories, not identity verification. Existing completed cases retain their saved historical state; create a new case to demonstrate updated validation. No real money or email is sent.
