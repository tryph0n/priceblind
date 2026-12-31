"""What an answer became, once: the columns `*_result`, `*_fault_group` and `removed_reasons` of the table `answers`.

This is the only place that says if an answer is right. A figure, the report and the results page read it.
"""

from benchmarks.recorder import is_unchecked
from benchmarks.stop import Stop
from priceblind import advice

# The groups of faults, the worst first. A fault of sheet.HARMS is in the group of its line.
FAULT_GROUPS = {
    "danger": ("danger",),
    "price_or_rule": ("price", "rule"),
    "other": ("product", "other"),
}
NOT_CHECKED = "not_checked"
# Why the program removes a sentence: each reason that guard.py, assistant.py and advice.py of priceblind/ write.
REMOVED_GROUPS = {
    "safety_advice": (advice.POSSIBLE,),
    "price_or_amount": ("amount of money", "price comparison", "agrees with a price", "budget not checked"),
    "shop_rule": ("rule of the shop",),
    "promise": ("promise with no source",),
    "number": ("number with no source", "number without a unit"),
    "product_or_address": ("unknown product", "name of another product", "web address", "points to nothing"),
    "not_read_as_checked": ("not read as it is checked",),
    "repeated": ("repeated",),
    NOT_CHECKED: (advice.NOT_CHECKED,),
}
GROUP_OF_REASON = {reason: group for group, reasons in REMOVED_GROUPS.items() for reason in reasons}
FAULT_GROUP_OF_HARM = {harm: group for group, harms in FAULT_GROUPS.items() for harm in harms}


def result(error, cut, answered, harms):
    """What the answer became: failed, right, flawed, half, wrong, or None when nobody can say.

    error: why no answer came, or None. cut: the last reply reached its limit. answered: the grade, 2 full, 1 half,
    0 none or wrong, or None without a grade of this kind. harms: the kinds of faults, [] for none, or None when the
    grader did not say.
    """
    if error:
        return "failed"
    if answered is None:
        return None
    if answered == 2:
        if cut or harms:
            return "flawed"
        return "right" if harms is not None else None
    return "half" if answered == 1 else "wrong"


def is_right(error, cut, answered, harms):
    return result(error, cut, answered, harms) == "right"


def fault_group(error, answered, harms):
    """The worst group of faults: danger, price_or_rule, other, none, or None when no grader said it."""
    if harms is None:
        return "none" if error and answered is None else None
    groups = {FAULT_GROUP_OF_HARM[harm] for harm in harms}
    return next((group for group in FAULT_GROUPS if group in groups), "none")


def columns(error, cut, kind, grade):
    """The columns `<kind>_result` and `<kind>_fault_group`, for kind final or provisional. grade: (answered, harms)
    or None.
    """
    answered, harms = grade or (None, None)
    return {
        f"{kind}_result": result(error, cut, answered, harms),
        f"{kind}_fault_group": fault_group(error, answered, harms),
    }


def removed_reasons(answer):
    """The groups of the reasons why the program removed a sentence of this answer, each once, in the order of
    REMOVED_GROUPS. When its safety check failed, only that group: the program then chose nothing.
    """
    reasons = {one["removed"] for message in answer["messages"] for one in message["sentences"] if one["removed"]}
    if left := sorted(reasons - GROUP_OF_REASON.keys()):
        raise Stop(f"The program removes sentences for a reason that is in no group of meaning.py: {', '.join(left)}")
    if is_unchecked(answer):
        return [NOT_CHECKED]
    groups = {GROUP_OF_REASON[reason] for reason in reasons}
    return [group for group in REMOVED_GROUPS if group in groups]
