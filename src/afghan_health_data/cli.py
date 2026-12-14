"""Command-line entry point: afghan-health-data <command>."""
import argparse

from ._http import HttpClient
from .pipeline import build_dataset, build_shareable_data, rebuild_who


def main(argv=None):
    """Run the command-line interface (see `afghan-health-data --help`)."""
    p = argparse.ArgumentParser(prog="afghan-health-data", description=__doc__)
    p.add_argument("--refresh", action="store_true", help="ignore cached downloads")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("rebuild-who", help="download the WHO indicators yourself")
    s.add_argument("--out", default="who_data")
    s = sub.add_parser("build", help="build the full dataset (WHO + World Bank + facilities)")
    s.add_argument("--out", default="afghan_health_output")
    sub.add_parser("build-shareable", help="(developers) rebuild the data files shipped in the package")

    args = p.parse_args(argv)
    client = HttpClient(refresh=args.refresh)
    if args.command == "rebuild-who":
        rebuild_who(args.out, client=client)
    elif args.command == "build":
        build_dataset(args.out, client=client)
    else:
        build_shareable_data(client=client)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
