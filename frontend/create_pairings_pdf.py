"""Printable pairing list for the current round (to post at the venue)."""
from datetime import datetime
from typing import Dict

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from backend.state.SwissTournament import SwissTournament


def _format_points(points: float) -> str:
    """1.5 -> '1½', 2.0 -> '2', 0.5 -> '½'."""
    whole = int(points)
    half = abs(points - whole) >= 0.25
    if half and whole == 0:
        return "½"
    if half:
        return f"{whole}½"
    return str(whole)


def _scores_before_last_round(tournament: SwissTournament) -> Dict[str, float]:
    """Each player's score before the most recent round.

    The live score already contains points from the current round (byes
    are scored when the round is paired), so it is rebuilt from the
    results of all earlier rounds instead.
    """
    scores = {name: 0.0 for name in tournament.players}
    for round_games in tournament.rounds[:-1]:
        for game in round_games:
            if not game.result:
                continue
            if game.black == "BYE":
                scores[game.white] += 1.0
            elif game.result == "1-0":
                scores[game.white] += 1.0
            elif game.result == "0-1":
                scores[game.black] += 1.0
            elif game.result == "1/2-1/2":
                scores[game.white] += 0.5
                scores[game.black] += 0.5
    return scores


def create_pairings_pdf(tournament: SwissTournament, filename: str) -> None:
    """Write the pairing list of the most recent round to a PDF.

    Columns: board, White (points before the round), result (blank until
    entered), Black (points before the round). Byes are listed last.

    Args:
        tournament: Tournament with at least one paired round.
        filename: Output path.

    Raises:
        ValueError: If no round has been paired yet.
    """
    if not tournament.rounds:
        raise ValueError("No round has been paired yet.")

    round_number = len(tournament.rounds)
    games = tournament.rounds[-1]
    scores = _scores_before_last_round(tournament)
    styles = getSampleStyleSheet()

    story = [
        Paragraph(f"<b>{tournament.name}</b>", styles["Title"]),
        Paragraph(f"Round {round_number} of {tournament.total_rounds} — Pairings", styles["Heading2"]),
        Spacer(1, 4 * mm),
    ]

    header = ["Board", "White", "Pts", "Result", "Pts", "Black"]
    rows = [header]
    board = 1
    bye_rows = []
    for game in games:
        white_points = _format_points(scores[game.white])
        if game.black == "BYE":
            bye_rows.append(["", game.white, white_points, "bye (1)", "", ""])
            continue
        result = game.result.replace("1/2", "½") if game.result else ""
        rows.append([str(board), game.white, white_points, result,
                     _format_points(scores[game.black]), game.black])
        board += 1
    rows.extend(bye_rows)

    table = Table(rows, colWidths=[16 * mm, 55 * mm, 14 * mm, 24 * mm, 14 * mm, 55 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 11),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 0), (4, -1), "CENTER"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f4f5")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#95a5a6")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(table)
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph(f"Printed {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles["Normal"]))

    SimpleDocTemplate(filename, pagesize=A4, title=f"{tournament.name} - Round {round_number}").build(story)
