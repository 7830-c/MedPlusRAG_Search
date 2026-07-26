"""
Parse a MedlinePlus Health Topic XML file into clean, structured JSON
records ready for chunking/embedding in a RAG pipeline.

Filters to English-language topics only (the file contains English and
Spanish topics mixed together).

Usage:
    python parse_medlineplus.py mplus_topics_2026-07-18.xml output.jsonl

Each line of output.jsonl is one JSON object representing one health topic:
    {
        "id": "...",
        "title": "...",
        "url": "...",
        "language": "English",
        "date_created": "...",
        "synonyms": ["...", "..."],
        "mesh_terms": ["...", "..."],
        "groups": ["...", "..."],
        "summary_text": "clean plain text, paragraphs separated by blank lines"
    }
"""

import sys
import json
import re
from lxml import etree

# Tags that mark a paragraph/list-item boundary inside the CDATA summary text
BLOCK_TAGS_RE = re.compile(r"</?(p|li|ul|ol|div|h[1-6])\b[^>]*>", re.IGNORECASE)
ANY_TAG_RE = re.compile(r"<[^>]+>")
BLOCK_TAGS = {"p", "li", "ul", "ol", "div", "h1", "h2", "h3", "h4", "h5", "h6"}


def clean_summary_text(summary_elem) -> str:
    """
    Convert a <full-summary> element into clean plain text, preserving
    paragraph/list boundaries as blank lines.

    Handles both formats seen in MedlinePlus data:
      1. CDATA text containing literal HTML-like tags, e.g.
         <full-summary>&lt;p&gt;...&lt;/p&gt;</full-summary> -- this is
         what the real downloaded XML files actually use.
      2. Real nested child elements, e.g.
         <full-summary><p>...</p></full-summary> -- shown in some of
         MedlinePlus's own documentation examples.
    """
    if summary_elem is None:
        return ""

    if len(summary_elem) > 0:
        # Case 2: real child elements -- walk the tree directly.
        lines = []

        def walk(node):
            if node.text and node.text.strip():
                lines.append(node.text.strip())
            for child in node:
                walk(child)
                if child.tail and child.tail.strip():
                    lines.append(child.tail.strip())
            if node.tag in BLOCK_TAGS:
                lines.append("")

        walk(summary_elem)
        text = "\n".join(lines)
    else:
        # Case 1: CDATA -- .text holds the raw string with literal tags.
        raw = summary_elem.text or ""
        text = BLOCK_TAGS_RE.sub("\n", raw)
        text = ANY_TAG_RE.sub("", text)

    lines = [ln.strip() for ln in text.split("\n")]
    lines = [ln for ln in lines if ln]
    return "\n\n".join(lines)


def parse_topics(xml_path: str, language: str = "English"):
    """
    Stream-parse the large MedlinePlus XML file one <health-topic> at a time
    so we never hold the full tree in memory. Yields only topics matching
    the requested language.
    """
    context = etree.iterparse(
        xml_path, events=("end",), tag="health-topic", recover=True
    )

    for _, elem in context:
        topic_language = elem.get("language")

        if language and topic_language != language:
            elem.clear()
            while elem.getprevious() is not None:
                del elem.getparent()[0]
            continue

        topic_id = elem.get("id")
        title = elem.get("title")
        url = elem.get("url")
        date_created = elem.get("date-created")

        synonyms = [
            (syn.text or "").strip()
            for syn in elem.findall("also-called")
            if syn.text
        ]

        mesh_terms = [
            (mesh.text or "").strip()
            for mesh in elem.findall("mesh-heading/descriptor")
            if mesh.text
        ]

        groups = [
            (g.text or "").strip()
            for g in elem.findall("group")
            if g.text
        ]

        # topics this one points to via its "Related Topics" sidebar
        related_topics = [
            {"title": (rt.text or "").strip(), "url": rt.get("url")}
            for rt in elem.findall("related-topic")
        ]

        # alternate names shown on the alphabetical topic list
        # (e.g. "Shaking Palsy see Parkinson's Disease")
        see_also = [
            (sr.text or "").strip()
            for sr in elem.findall("see-reference")
            if sr.text
        ]

        # every external/internal resource link MedlinePlus curates for this
        # topic -- includes the "Encyclopedia" and "Diagnosis and Tests"
        # category links (title + url only, not full article text)
        related_resources = []
        for site in elem.findall("site"):
            related_resources.append({
                "title": site.get("title"),
                "url": site.get("url"),
                "categories": [
                    (c.text or "").strip()
                    for c in site.findall("information-category")
                    if c.text
                ],
                "organizations": [
                    (o.text or "").strip()
                    for o in site.findall("organization")
                    if o.text
                ],
            })

        primary_institute_elem = elem.find("primary-institute")
        primary_institute = (
            (primary_institute_elem.text or "").strip()
            if primary_institute_elem is not None
            else None
        )

        summary_elem = elem.find("full-summary")
        summary_text = clean_summary_text(summary_elem)

        record = {
            "id": topic_id,
            "title": title,
            "url": url,
            "language": topic_language,
            "date_created": date_created,
            "synonyms": synonyms,
            "mesh_terms": mesh_terms,
            "groups": groups,
            "related_topics": related_topics,
            "see_also": see_also,
            "primary_institute": primary_institute,
            "related_resources": related_resources,
            "summary_text": summary_text,
        }

        yield record

        # free memory: clear this element and earlier siblings
        elem.clear()
        while elem.getprevious() is not None:
            del elem.getparent()[0]


def main():
    if len(sys.argv) < 3:
        print("Usage: python parse_medlineplus.py <input.xml> <output.jsonl> [language]")
        print("  language defaults to 'English'; pass 'all' to keep every language")
        sys.exit(1)

    xml_path, out_path = sys.argv[1], sys.argv[2]
    language = sys.argv[3] if len(sys.argv) > 3 else "English"
    language = None if language.lower() == "all" else language

    count = 0
    with open(out_path, "w", encoding="utf-8") as out_f:
        for record in parse_topics(xml_path, language=language):
            out_f.write(json.dumps(record, ensure_ascii=False) + "\n")
            count += 1
            if count % 500 == 0:
                print(f"Parsed {count} topics...")

    print(f"Done. Parsed {count} topics -> {out_path}")


if __name__ == "__main__":
    main()