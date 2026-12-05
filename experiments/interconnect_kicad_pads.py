"""Run inside pinned KiCad Python, validating land numbers in the libraries actually loaded."""
import json
import sys
from pathlib import Path


def check(model, project, stock):
    import pcbnew

    rows = []
    library_pads = {}
    for part in model["components"]:
        footprint = part["footprint"]
        if not footprint:
            continue
        library, name = footprint.split(":")
        directory = project / "Rover.pretty" if library == "Rover" else stock / (library + ".pretty")
        if footprint not in library_pads:
            native = pcbnew.FootprintLoad(str(directory), name)
            library_pads[footprint] = (
                sorted({pad.GetNumber() for pad in native.Pads() if pad.GetNumber()}) if native else None
            )
        numbers = library_pads[footprint]
        required = set(part["pins"])
        rows.append({
            "reference": part["reference"], "footprint": footprint, "loaded": numbers is not None,
            "native_numbered_pads": numbers, "missing": sorted(required - set(numbers or [])),
            "unexpected": sorted(set(numbers or []) - required),
        })
    return {"kicad":pcbnew.FullVersion(), "checked":len(rows), "rows":rows,
            "failed":sum(not r["loaded"] or bool(r["missing"] or r["unexpected"]) for r in rows)}


if __name__ == "__main__":
    model, project, output = map(Path,sys.argv[1:])
    report = check(json.loads(model.read_text()),project,Path("/usr/share/kicad/footprints"))
    output.write_text(json.dumps(report,indent=2)+"\n")
    sys.exit(1 if report["failed"] else 0)
