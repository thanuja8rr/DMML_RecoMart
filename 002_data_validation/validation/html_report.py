from datetime import datetime

import pdfkit
from pathlib import Path


def generate_pdf_report(html_path: str, pdf_path: str):
    """
    Converts an existing HTML report to PDF.
    Keeps HTML as source of truth.
    """

    html_path = Path(html_path)
    pdf_path = Path(pdf_path)

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdfkit.from_file(str(html_path), str(pdf_path))



def generate_html_report(reports, output_path):
    """
    Generates a single consolidated HTML report for all datasets.
    Supports:
      - RAW (pre-transform) profiling + validations + null chart
      - TRANSFORMED (post-transform) profiling + validations + null chart
    """

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    html = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Data Quality Report</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                background-color: #f4f6f8;
                padding: 20px;
            }}

            h1 {{
                color: #2c3e50;
            }}

            h2 {{
                color: #34495e;
                margin-top: 0;
            }}

            h3 {{
                margin-top: 24px;
                color: #2c3e50;
            }}

            h4 {{
                margin-top: 16px;
                color: #34495e;
            }}

            .dataset {{
                background: #ffffff;
                padding: 20px;
                margin-bottom: 30px;
                border-radius: 8px;
                box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
            }}

            .pass {{
                background-color: #e6ffe6;
            }}

            .error {{
                background-color: #ffe6e6;
            }}

            .warn {{
                background-color: #fff3cd;
            }}

            table {{
                width: 100%;
                border-collapse: collapse;
                margin-top: 12px;
            }}

            th, td {{
                border: 1px solid #dddddd;
                padding: 8px;
                text-align: left;
            }}

            th {{
                background-color: #eeeeee;
            }}

            .badge {{
                display: inline-block;
                padding: 6px 10px;
                border-radius: 4px;
                font-weight: bold;
                font-size: 12px;
            }}

            .badge-pass {{
                background-color: #2ecc71;
                color: white;
            }}

            .badge-fail {{
                background-color: #e74c3c;
                color: white;
            }}

            img {{
                margin-top: 10px;
                max-width: 100%;
            }}

            .footer {{
                margin-top: 40px;
                font-size: 12px;
                color: #777;
            }}
        </style>
    </head>
    <body>

    <h1>📊 Data Quality Report</h1>
    <p><b>Generated at:</b> {now}</p>
    """

    for r in reports:
        status_badge = (
            '<span class="badge badge-pass">PASS</span>'
            if r["status"] == "PASS"
            else '<span class="badge badge-fail">FAIL</span>'
        )

        html += f"""
        <div class="dataset">
            <h2>Dataset: {r['dataset']}</h2>
            <p><b>Date:</b> {r['date']}</p>
            <p><b>Status:</b> {status_badge}</p>
            <p><b>Quality Score:</b> {r['quality_score']} / 100</p>

            <h3>RAW DATA (Pre-transform)</h3>
            <ul>
                <li>Row count: {r['raw']['profile']['row_count']}</li>
                <li>Column count: {r['raw']['profile']['column_count']}</li>
            </ul>

            <h4>Null Percentage (RAW)</h4>
            <img src="data:image/png;base64,{r['raw']['null_chart']}" />

            <h3>TRANSFORMED DATA (Post-transform)</h3>
            <ul>
                <li>Row count: {r['transformed']['profile']['row_count']}</li>
                <li>Column count: {r['transformed']['profile']['column_count']}</li>
            </ul>

            <h4>Null Percentage (TRANSFORMED)</h4>
            <img src="data:image/png;base64,{r['transformed']['null_chart']}" />

            <h3>Validation Results</h3>
            <table>
                <tr>
                    <th>Stage</th>
                    <th>Rule</th>
                    <th>Status</th>
                    <th>Severity</th>
                </tr>
        """

        # PRE-TRANSFORM validations
        for v in r["raw"]["validations"]:
            row_class = "pass" if v["passed"] else "error"
            html += f"""
                <tr class="{row_class}">
                    <td>PRE</td>
                    <td>{v['rule']}</td>
                    <td>{"PASS" if v["passed"] else "FAIL"}</td>
                    <td>{v["severity"]}</td>
                </tr>
            """

        # POST-TRANSFORM validations
        for v in r["transformed"]["validations"]:
            if v["passed"]:
                row_class = "pass"
            else:
                row_class = "error" if v["severity"] == "ERROR" else "warn"

            html += f"""
                <tr class="{row_class}">
                    <td>POST</td>
                    <td>{v['rule']}</td>
                    <td>{"PASS" if v["passed"] else "FAIL"}</td>
                    <td>{v["severity"]}</td>
                </tr>
            """

        html += """
            </table>
        </div>
        """

    html += """
        <div class="footer">
            Generated by the Data Validation Framework
        </div>

    </body>
    </html>
    """

    # IMPORTANT: UTF-8 to support emojis on Windows
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
