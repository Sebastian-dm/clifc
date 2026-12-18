import click

from clifc._version import __version__
from clifc.commands.crop import crop
from clifc.commands.merge import merge
from clifc.commands.propagate import propagate
from clifc.commands.propcheck import propcheck
from clifc.commands.valueextract import valueextract


@click.group()
@click.version_option(__version__, "--version", prog_name="clifc")
def cli():
    pass

cli.add_command(crop)
cli.add_command(merge)
cli.add_command(propagate)
cli.add_command(propcheck)
cli.add_command(valueextract)

if __name__ == "__main__":
    cli(prog_name="clifc")