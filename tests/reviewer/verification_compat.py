"""Offline interpretation of synthetic required-check records, never a binary run."""


def required_result(verification):
    expected = {"ACCEPT": (0, "PASS"), "REJECT": (1, "FAIL"), "REFUSE": (2, "INCONCLUSIVE")}
    status = verification["status"]
    if status in expected:
        code, result = expected[status]
        if verification["exitCode"] == code:
            return result
    return "INCONCLUSIVE"


def conversion_result(observation):
    output = observation["stdout"]
    code = observation["exit"]
    if code == 2 or not output:
        return "INCONCLUSIVE"
    if "testIds" in observation:
        tests = output["tests"]
        selected = observation["testIds"]
        if (
            output["version"] != "invaris.test-result/v1alpha1"
            or not selected
            or len(set(selected)) != len(selected)
            or [t["id"] for t in tests] != selected
            or any(t["status"] not in {"PASS", "ASSERTION_FAILED"} for t in tests)
        ):
            return "INCONCLUSIVE"
        failed = any(t["status"] == "ASSERTION_FAILED" for t in tests)
        if code == int(failed):
            return "FAIL" if failed else "PASS"
    elif output["version"] == "invaris.validity-result/v1alpha1":
        if (code, output["status"]) in ((0, "VALID"), (1, "INVALID")):
            return output["status"]
    return "INCONCLUSIVE"
