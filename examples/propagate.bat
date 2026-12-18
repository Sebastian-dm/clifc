@echo off
REM Usage: clifc propagate [OPTIONS] INPUT_PATH
REM   Assign psets of IfcRelAggregates parents to the objects they aggregate.
REM
REM Options:
REM   -o, --output_file FILE         Output file (single input only)
REM   --pset TEXT                    Pset name(s) to propagate (default: all)
REM   --recursive / --no-recursive   Follow nested aggregation
REM   --on-conflict [skip|overwrite]
REM   --include-quantities           Also propagate IfcElementQuantity
REM   --dry-run                      Do not write files
REM   -v, --verbose

cd /d "%~dp0/.."
call ".venv/Scripts/activate"
python "src/clifc/cli.py" propagate^
	--pset KKU^
	-o examples/propagated.ifc^
	models/model-1.ifc
pause
