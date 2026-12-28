"""Bundle the guided review into the classic report without a build tool or network."""
import json
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "journey"


def _asset(name):
    return (ASSETS / name).read_text(encoding="utf-8")


def render(payload):
    """Keep the original graph and diffs in one place. Mount from inert data at runtime."""
    if not payload.get("journey"):
        raise ValueError("Missing journey data")
    v2 = "v2" in payload["journey"]
    reader = bool(payload["journey"].get("v2", {}).get("reader"))
    styles = "\n".join(map(_asset, (
        "style.css", "journey.css", "examples.css",
        *(("v2.css",) if v2 else ()),
        *(("reader-shell.css", "reader.css", "reader-findings.css", "reader-draft.css") if reader else ()),
        *(("verification.css",) if v2 else ()),
    )))
    licence = _asset("vendor/LICENSE.highlight.js")
    scripts = "\n;\n".join(map(_asset, (
        "app.js", "vendor/highlight.min.js", "syntax.js", "diff.js", "examples.js",
        "review.js", "implementation.js", "journey.js",
        *(("v2.js", "verification.js") if v2 else ()),
        *(("reader-shell.js", "reader-content.js", "reader-findings.js", "reader-draft.js") if reader else ()),
    )))
    # Highlight.js has a literal HTML comment opener in its XML grammar.
    scripts = scripts.replace("<!--", r"\x3c!--")
    if "</script" in scripts.lower():
        raise ValueError("Unexpected closing script tag in journey assets")
    template = _asset("template.html").replace("/*STYLE*/", styles)
    return (
        '<div id="scenario-host"><iframe title="Guided pull request review" id="journey-frame" '
        'style="display:block;width:100%;height:100vh;height:100dvh;border:0"></iframe></div>\n'
        '<script type="application/json" id="journey-template">'
        + json.dumps(template).replace("<", r"\u003c") + '</script>\n'
        + '<script type="text/plain" id="journey-source">\n/*\n' + licence + '\n*/\n'
        + scripts + '\n;render();\n</script>\n'
        + '<script>\n' + _asset("mount.js") + '\n</script>\n'
    )
