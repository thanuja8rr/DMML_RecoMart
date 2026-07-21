import matplotlib.pyplot as plt
import base64
from io import BytesIO


def null_chart(profile):
    """
    Generates a null percentage bar chart.
    Supports:
      - RAW profile (uses profile['nulls'])
      - TRANSFORMED profile (uses profile['columns'][...]['null_pct'])
    """

    null_pct = {}

    # -------- RAW PROFILE --------
    if "nulls" in profile:
        row_count = profile.get("row_count", 0) or 1
        for col, null_count in profile["nulls"].items():
            null_pct[col] = (null_count / row_count) * 100

    # -------- TRANSFORMED PROFILE --------
    elif "columns" in profile:
        for col, stats in profile["columns"].items():
            null_pct[col] = stats.get("null_pct", 0)

    else:
        raise ValueError("Unsupported profile format for null_chart")

    if not null_pct:
        return ""

    # Plot
    plt.figure(figsize=(10, 4))
    plt.bar(null_pct.keys(), null_pct.values())
    plt.xticks(rotation=90)
    plt.ylabel("Null Percentage")
    plt.title("Null Percentage by Column")
    plt.tight_layout()

    buffer = BytesIO()
    plt.savefig(buffer, format="png")
    plt.close()

    buffer.seek(0)
    return base64.b64encode(buffer.read()).decode("utf-8")
