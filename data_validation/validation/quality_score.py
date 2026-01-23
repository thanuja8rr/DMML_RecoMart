def compute_quality_score(validations):
    score = 100

    for v in validations:
        if not v["passed"]:
            if v["severity"] == "ERROR":
                score -= 10
            elif v["severity"] == "WARN":
                score -= 5

    return max(score, 0)