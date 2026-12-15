@echo off
REM Usage: clifc crop rect INPUT_FILE --xmin X --ymin Y --xmax X --ymax Y [OPTIONS]
REM   Other modes: bounds (optional sides), radius (--x --y --radius), polygon (--point "X,Y" ...)
REM   See docs/commands.md or: clifc crop --help
REM Options:
REM   -o, --output_file TEXT          Output IFC file
REM   --include [touching|inside]     Keep touching elements or only fully inside ones
REM   --footprint [bounds|vertex]     Judge elements by bounding rectangle or vertices
REM   -v, --verbose                   Enable verbose output

cd /d "%~dp0/.."
call ".venv/Scripts/activate"
python "src/clifc/cli.py" crop rect^
       models/model-1.ifc^
       --xmin 627506 --ymin 1147884.1 --xmax 627538 --ymax 1147902.9^
       -o cropped.ifc
pause
