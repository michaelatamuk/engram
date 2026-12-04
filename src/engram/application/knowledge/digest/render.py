"""Render a digest dictionary as markdown."""

from __future__ import annotations


def render_digest(data: dict) -> str:
    lines = [f"# Digest {data['date']}", ""]

    def section(title: str, items: list[str]) -> None:
        if not items:
            return
        lines.append(f"## {title}")
        lines.extend(items)
        lines.append("")

    section(
        "Changed recently",
        [f"- {item['ts'][:10]} {item['kind']} {item['ref']}" for item in data["recent"]],
    )
    section(
        "Open tasks",
        [f"- [ ] {item['task']} ({item['path']})" for item in data["tasks"]],
    )
    section(
        "Upcoming meetings",
        [
            f"- {item['start']} {item['summary']} ({item['path']})"
            + (f" at {item['location']}" if item.get("location") else "")
            for item in data.get("meetings", [])
        ],
    )
    section(
        "On this day",
        [f"- {item['created'][:10]} {item['path']}" for item in data["on_this_day"]],
    )
    section(
        "Projects in motion",
        [f"- {item['project']} ({item['notes']} notes)" for item in data["projects"]],
    )
    section(
        "Questions with no answer",
        [f"- \"{item['text']}\" ({item['attempts']}x)" for item in data["zero_results"]],
    )
    if data["serendipity"]:
        section("Worth revisiting", [f"- {data['serendipity']}"])
    section(
        "Saved searches",
        [
            f"- {item['name']}: {item['count']} results"
            + (f", top {item['top']}" if item["top"] else "")
            + (" · stale" if item.get("stale") else "")
            for item in data["saved"]
        ],
    )
    section(
        "Reviews due",
        [
            f"- “{item['quote']}” ({item['path']})"
            for item in data.get("reviews", [])
        ],
    )

    return "\n".join(lines).rstrip() + "\n"
