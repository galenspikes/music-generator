# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The importer's endpoints, for ``app.include_router(router)``. The uploaded PDF
is read in memory and discarded: nothing is written to disk."""

from __future__ import annotations

import io

import yaml
from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel

from beta.leadsheet import chart as charts
from beta.leadsheet import extract
from musicgen.web import storage

router = APIRouter(prefix="/api/leadsheet")

_MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB


class EmitChartRequest(BaseModel):
    chart: dict
    transpose: int = 0


def _song_response(song_yaml: str) -> dict:
    """An emitted song, with the values it gives the rack's controls."""
    return {"song_yaml": song_yaml,
            "song_spec": storage.song_spec(yaml.safe_load(song_yaml))}


def _chart_response(chart: dict, warnings: list[str]) -> dict:
    song = {"song_yaml": None, "song_spec": None}
    if chart.get("sections"):
        try:
            song = _song_response(charts.ir_to_song_yml(chart))
        except charts.LeadSheetError as exc:
            warnings = [*warnings, f"Couldn't generate song.yml yet: {exc}"]
    return {"chart": chart, "warnings": warnings, **song}


@router.post("/extract")
async def extract_leadsheet(file: UploadFile) -> dict:
    """Upload a lead-sheet PDF; extract its chords/form via the text layer."""
    data = await file.read()
    if len(data) > _MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF too large (20 MB limit).")
    try:
        result = extract.extract_pdf_chart(io.BytesIO(data))
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Couldn't read that as a PDF: {exc}") from exc
    return _chart_response(result.chart, result.warnings)


@router.post("/emit")
def emit_leadsheet(req: EmitChartRequest) -> dict:
    """Re-emit song.yml from a chart the user has edited in the review UI."""
    try:
        song_yaml = charts.ir_to_song_yml(req.chart, transpose=req.transpose)
    except charts.LeadSheetError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _song_response(song_yaml)
