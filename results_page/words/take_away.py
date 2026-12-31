"""What is under each view: its link, its rows, its chart and its code, for a reader who takes them away."""

WORDS = {
    "title": "Keep or share this view",
    "copy": "Copy the link to this view",
    "rows": "Rows (CSV)",
    "formula": "A spreadsheet can read a text that starts with “=”, “+”, “-” or “@” as a formula."
    " To open the rows as plain text:"
    " in Excel, choose Data, From Text/CSV, then “Do not detect data types”;"
    " in LibreOffice, give the columns the type Text.",
    "chart": "Chart (SVG)",
    "chart_missing": "No picture: the chart was not on the page when you asked.",
    # The last line of the picture.
    "source": "Asked: {days}. {page}",
    "sql": "Same query in SQL",
    "python": "Same query in Python",
    "console": "Run it on Hugging Face (new tab)",
    "too_long": "This query is too long for a link to Hugging Face: copy it.",
    "latest": "There, it reads the latest version of the files.",
}
