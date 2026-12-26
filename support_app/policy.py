"""Policy decisions are deterministic, versioned, and independent of the LLM."""
import json
from datetime import date
from .state import PolicyResult
from .store import BASE
from .validation import blocked

def load_policy():
    policy = json.loads((BASE/"policy.json").read_text(encoding="utf-8"))
    for key in ("damaged_days","wrong_item_days","change_mind_days","defect_refund_days"):
        if type(policy[key]) is not int or not 0 <= policy[key] <= 365:
            raise ValueError("Invalid policy window")
    return policy

def evaluate(order, complaint_type, complaint_date, rules=None, *, validation=None) -> PolicyResult:
    rules = rules or load_policy()
    version = rules["version"]
    def result(age, options, reason):
        return {"version":version, "age_days":age, "options":options,
                "refund_eligible":"refund" in options, "reason":reason}
    if not order:
        return result(None, [], validation["reason"] if blocked(validation) else "Order not found. A valid order ID is required.")
    age = (date.fromisoformat(complaint_date) - date.fromisoformat(order["delivered"])).days
    if blocked(validation):
        return result(age, [], validation["reason"])
    if age < 0:
        return result(age, [], "Complaint date is before delivery; verify the dates.")
    if complaint_type == "damaged":
        days=rules["damaged_days"]
        if age <= days:
            return result(age, ["refund","replacement"], f"Reported {age} days after delivery; damaged items are eligible within {days} days (inclusive).")
        return result(age, [], f"Reported after {age} days; damaged-item refund/replacement window is {days} days.")
    if complaint_type == "wrong_item":
        days=rules["wrong_item_days"]
        return result(age, ["refund","replacement"] if age<=days else [], f"Wrong item reported after {age} days; policy window is {days} days (inclusive).")
    if complaint_type == "changed_mind":
        days=rules["change_mind_days"]
        unused_ok = bool(order["unused"]) or not rules["change_mind_requires_unused"]
        options = ["refund"] if age<=days and unused_ok else []
        return result(age, options, f"Change-of-mind returns require {days} days or fewer" + (" and an unused item." if rules["change_mind_requires_unused"] else ".") + f" Age: {age} days; unused: {bool(order['unused'])}.")
    if complaint_type == "defect":
        days=rules["defect_refund_days"]
        if age<=days:
            return result(age, ["refund","replacement"], f"Defect reported within the {days}-day refund/replacement window.")
        if age<=order["warranty_days"] and order["warranty_days"]>0:
            return result(age, ["repair"], f"Refund window expired; {age} days is within the {order['warranty_days']}-day demo warranty. Repair assessment available.")
        return result(age, [], "The refund and warranty windows have expired.")
    return result(age, [], "Complaint type unclear; ask for more details before deciding eligibility.")
