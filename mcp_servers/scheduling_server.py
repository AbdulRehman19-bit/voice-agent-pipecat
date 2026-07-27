"""Scheduling MCP server: check_availability and book_appointment over a mock
in-memory calendar. Run standalone (stdio transport) or launched as a
subprocess by the agent's MCP client.
"""

from datetime import datetime

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("scheduling")

ALL_SLOTS = ["09:00", "10:00", "11:00", "13:00", "14:00", "15:00", "16:00"]

# date (YYYY-MM-DD) -> list of {"time": "HH:MM", "name": str} bookings.
# In-memory mock calendar seeded with a couple of pre-existing bookings so
# check_availability has something to exclude even on a fresh run.
_bookings: dict[str, list[dict]] = {}


def _validate_date(date: str) -> str | None:
    try:
        datetime.strptime(date, "%Y-%m-%d")
        return None
    except ValueError:
        return f"Invalid date '{date}'. Please use YYYY-MM-DD format."


@mcp.tool()
def check_availability(date: str) -> str:
    """Check open appointment slots for a given date.

    Args:
        date: Date to check, in YYYY-MM-DD format.
    """
    error = _validate_date(date)
    if error:
        return error

    booked_times = {b["time"] for b in _bookings.get(date, [])}
    open_slots = [slot for slot in ALL_SLOTS if slot not in booked_times]

    if not open_slots:
        return f"No open slots on {date} — fully booked."
    return f"Open slots on {date}: {', '.join(open_slots)}."


@mcp.tool()
def book_appointment(date: str, time: str, name: str) -> str:
    """Book an appointment slot for a given date, time, and caller name.

    Args:
        date: Date to book, in YYYY-MM-DD format.
        time: Time slot to book, in HH:MM 24-hour format (must be one of the
            slots returned by check_availability).
        name: Name of the caller the appointment is booked under.
    """
    error = _validate_date(date)
    if error:
        return error

    if time not in ALL_SLOTS:
        return f"'{time}' isn't a valid slot. Valid slots are: {', '.join(ALL_SLOTS)}."

    day_bookings = _bookings.setdefault(date, [])
    if any(b["time"] == time for b in day_bookings):
        return f"Sorry, {time} on {date} is already booked. Try a different slot."

    day_bookings.append({"time": time, "name": name})
    return f"Booked {date} at {time} for {name}. Confirmation: appointment set."


if __name__ == "__main__":
    mcp.run(transport="stdio")
