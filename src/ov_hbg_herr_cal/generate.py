"""Create the published OV Helsingborg home-match iCalendar feed."""

from __future__ import annotations

import argparse
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

from .calendar import render_calendar
from .filtering import CompetitionMatch, HANDBOLLSLIGAN, select_ov_home_matches
from .source import Match, ProfixioSource


def calendar_from_league_matches(matches: list[Match]) -> str:
    """Turn the official league schedule into the current published calendar."""
    competition_matches = [CompetitionMatch(HANDBOLLSLIGAN, match) for match in matches]
    return render_calendar(select_ov_home_matches(competition_matches))


def read_ics(path: Path) -> list[Match]:
    text = re.sub(r"\r?\n[ \t]", "", path.read_text(encoding="utf-8-sig"))
    if not text.startswith("BEGIN:VCALENDAR") or not text.rstrip().endswith("END:VCALENDAR"):
        raise ValueError("Ogiltig ICS-fil")
    matches = []
    for event in re.findall(r"BEGIN:VEVENT\n(.*?)\nEND:VEVENT", text, re.S):
        fields = dict(line.split(":", 1) for line in event.splitlines() if ":" in line)
        home, away = fields["SUMMARY"].split(" - ", 1)
        start = datetime.strptime(fields["DTSTART"], "%Y%m%dT%H%M%SZ").replace(
            tzinfo=ZoneInfo("UTC")).astimezone(ZoneInfo("Europe/Stockholm"))
        months = "jan feb mar apr maj jun jul aug sep okt nov dec".split()
        venue = fields.get("LOCATION", "").replace(r"\,", ",")
        parts = venue.split(", ")
        if len(parts) == 2 and parts[0] == parts[1]:
            venue = parts[0]
        matches.append(Match(
            match_id=fields["UID"].removeprefix("pro-mce-"),
            date=f"{start.day} {months[start.month-1]} {start.year}",
            time=start.strftime("%H:%M"), home_team=home, away_team=away,
            venue=venue or None, source_url=fields["URL"],
        ))
    if not matches or not any(m.home_team == "OV Helsingborg HK" for m in matches):
        raise ValueError("Inga hemmamatcher i ICS")
    return matches


def write_calendar(output_path: Path, input_path: Path | None = None) -> int:
    """Fetch the official schedule and write the selected home matches to disk."""
    calendar = calendar_from_league_matches(read_ics(input_path) if input_path else ProfixioSource().fetch_matches())
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(calendar, encoding="utf-8", newline="")
    return calendar.count("BEGIN:VEVENT")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate OV Helsingborg's home-match calendar.")
    parser.add_argument("--output", type=Path, required=True, help="Path for the generated .ics file")
    parser.add_argument("--input-ics", type=Path)
    arguments = parser.parse_args()
    count = write_calendar(arguments.output, arguments.input_ics)
    print(f"Wrote {count} OV Helsingborg home matches to {arguments.output}")


if __name__ == "__main__":
    main()
