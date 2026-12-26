"""Conservative order/product claim matching, not an identity or fraud verification system."""
import re

# Aliases for the small fictional catalogue, and common conflicting product categories.
ALIASES={
    "headphones": ["headphones","headphone","headset","headsets","earphones","earbuds","earbud"],
    "speaker": ["speaker","speakers","bluetooth speaker"],
    "keyboard": ["keyboard","keyboards"],
    "lamp": ["desk lamp","lamp","lamps"],
    "mouse": ["computer mouse","mouse","mice"],
    "bag": ["travel bag","bag","bags","suitcase","luggage"],
    "phone": ["iphone","i phone","smartphone","smart phone","mobile phone","cell phone","phone","phones","mobile"],
    "laptop": ["laptop","laptops","notebook","macbook"],
    "tablet": ["tablet","tablets","ipad","i pad"],
    "tv": ["television","tv","monitor"],
    "camera": ["camera","cameras"],
    "washing_machine": ["washing machine","washer"],
    "watch": ["watch","smartwatch","smart watch"],
    "shoes": ["shoes","shoe","sneakers"],
    "charger": ["charger","charging adapter"],
    "refrigerator": ["refrigerator","fridge"],
}
ORDER_REF=re.compile(r"\border\s*(?:id\s*|number\s*|no\.?\s*)?#?\s*(\d{1,12})\b",re.I)
PURCHASE=re.compile(r"\b(?:ordered|bought|purch(?:as|es)(?:ed|e)?|paid for)\s+(.{1,120})",re.I)
CUT=re.compile(r"\b(?:but|however|yet|instead|and (?:received|got|want|need)|i (?:want|need|would|received|got)|please|because|which|arrived|was delivered|is damaged|was damaged|has stopped|stopped working|does not work)\b|[.!?;,]",re.I)

def normalize(text):
    return " ".join(re.findall(r"[a-z0-9]+",text.lower()))

def categories(text):
    text=normalize(text)
    result=set()
    for cat, aliases in ALIASES.items():
        if any(re.search(r"(?<![a-z0-9])"+re.escape(normalize(alias))+r"(?![a-z0-9])",text) for alias in aliases):
            result.add(cat)
    return result

def blocked(validation):
    return bool(validation and validation.get("status") in ("order_conflict","not_found","product_mismatch","product_unclear"))

def verify_claim(state, order):
    complaint=state.get("complaint","")
    order_id=state.get("order_id","")
    refs=set(ORDER_REF.findall(complaint))
    expected=order["product"] if order else ""
    def result(status, claimed, reason):
        return {"status":status,"claimed_product":claimed,"ordered_product":expected,"reason":reason}
    if refs and (len(refs)>1 or order_id not in refs):
        return result("order_conflict","", "Order ID in the complaint conflicts with the selected order ID. Confirm the original order number.")
    if not order:
        return result("not_found","", "Order not found. A valid order ID is required.")
    expected_cats=categories(expected)
    explicit=state.get("claimed_product","").strip()
    match=PURCHASE.search(complaint)
    phrase=CUT.split(match.group(1),maxsplit=1)[0].strip() if match else ""
    # For wrong-delivery complaints, a received product may intentionally differ
    # from the ordered one. Compare only the explicitly identified ordered product.
    wrong_item=state.get("intent",{}).get("complaint_type")=="wrong_item"
    sources=[]
    if explicit: sources.append(("entered product",explicit,True))
    if phrase: sources.append(("purchase statement",phrase,True))
    if not phrase and not wrong_item:
        sources.append(("complaint",complaint,False))
    confirmed=[]
    for source,text,strict in sources:
        cats=categories(text)
        if cats:
            if cats==expected_cats and cats:
                confirmed.append(text if strict else expected)
            elif cats.isdisjoint(expected_cats) and expected_cats:
                return result("product_mismatch",text if strict else ", ".join(sorted(cats)),
                              f"Product mismatch: complaint identifies {text if strict else ', '.join(sorted(cats))}, but order #{order_id} contains {expected}. Confirm the correct order and product.")
            elif cats!=expected_cats:
                return result("product_unclear",text if strict else ", ".join(sorted(cats)),
                              "Multiple or conflicting products were mentioned. Confirm which product was originally ordered.")
        elif strict:
            clean=normalize(text)
            generic=clean in {"it","a product","the product","my product","this product","this item","a item","an item","the item","my item","an order","order","from you","from your store"}
            if re.fullmatch(r"(?:order\s+)?[0-9]+",clean): continue
            if clean==normalize(expected): confirmed.append(text)
            elif clean and not generic:
                # Do not call arbitrary unfamiliar product names definitively wrong.
                # Ask for confirmation rather than letting a refund proceed.
                return result("product_unclear",text,
                              f"The claimed product '{text}' could not be matched to order #{order_id}. Confirm the original product name.")
    if confirmed:
        return result("matched",confirmed[0],"The identified ordered product matches the stored order.")
    return result("not_stated","","Order ID was verified; the originally ordered product was not explicitly identified.")
