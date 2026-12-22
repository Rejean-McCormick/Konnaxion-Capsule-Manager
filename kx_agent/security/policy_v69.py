"""Host-owned policy profile validation; caller cannot change admission scope."""
STANDARD = "konnaxion-security-policy-v69-standard-compose"
REINFORCED = "konnaxion-security-policy-v69-reinforced"


def validate_policy_profile(doc):
    version = doc.get("policy_version")
    if version not in (STANDARD, REINFORCED):
        if "qualification_profile" in doc or str(version).startswith("konnaxion-security-policy-v69"):
            raise ValueError("unknown or mixed V6.9 policy profile")
        return
    if doc.get("qualification_profile") != version:
        raise ValueError("V6.9 host policy profile mismatch")
    if doc.get("require_reinforced_checks") is not (version == REINFORCED):
        raise ValueError("V6.9 host policy reinforced flag mismatch")


def transition(old, new):
    """Only a scoped policy transition; never replace identity or trust."""
    validate_policy_profile(new)
    if old.get("policy_version") != "konnaxion-security-policy-v68" or "qualification_profile" in old:
        raise ValueError("only existing V6.8 policy may migrate")
    if old.get("require_reinforced_checks") is True and new.get("policy_version") != REINFORCED:
        raise ValueError("reinforced policy cannot be downgraded")
    expected = dict(old, policy_version=new["policy_version"],
                    qualification_profile=new["policy_version"],
                    require_reinforced_checks=new["require_reinforced_checks"])
    if new.get("policy_version") not in (STANDARD, REINFORCED) or new != expected:
        raise ValueError("policy transition modifies identity/trust")
