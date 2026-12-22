"""Print a solved notebook as text, to proofread it: ``python authoring/show.py 01``."""
import sys
from pathlib import Path

import nbformat

COURSE = Path(__file__).resolve().parent.parent
path = next((COURSE / "solutions").glob(f"{sys.argv[1]}_*.ipynb"))
for cell in nbformat.read(path, as_version=4).cells:
    if cell.cell_type != "code":
        continue
    print("\n>>>", cell.source.strip().splitlines()[0][:110])
    for output in cell.outputs:
        if output.output_type == "stream":
            print(output.text.rstrip())
        elif output.output_type == "error":
            print("ERROR", output.ename, output.evalue)
        else:
            print(output.data.get("text/plain", "?").rstrip(), "[image]" if "image/png" in output.data else "")
