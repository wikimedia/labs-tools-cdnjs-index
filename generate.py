#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Create a static website out of output from the cdnjs API for directing people
to a reverse proxy of the cdnjs libraries.
"""

import argparse
import logging
import os
import urllib.parse

import jinja2
import requests


def main():
    argparser = argparse.ArgumentParser()
    argparser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        dest="loglevel",
        help="Increase logging verbosity",
    )
    argparser.add_argument(
        "--limit",
        dest="limit",
        metavar="<N>",
        type=int,
        help=(
            "Only process the first N libraries returned "
            "by the cdnjs API (useful for development)"
        ),
    )
    argparser.add_argument("outputpath", help="Path to html output")

    args = argparser.parse_args()

    logging.basicConfig(
        level=max(logging.DEBUG, logging.WARNING - (10 * args.loglevel)),
        format="%(asctime)s %(name)-12s %(levelname)-8s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )
    logging.captureWarnings(True)
    logger = logging.getLogger("generate")

    outputdir = args.outputpath

    with open("template.html.j2") as index_temp:
        html = jinja2.Template(index_temp.read(), autoescape=True)

    fields = "version,description,homepage,keywords,license,repository,author"
    upstream_url = "https://api.cdnjs.com/libraries"
    list_url = upstream_url + "?fields={}".format(fields)
    with requests.get(list_url, stream=True) as resp:
        json_resp = resp.json()

    all_packages = json_resp["results"]
    if args.limit is not None:
        all_packages = all_packages[:args.limit]

    libraries = []
    for package in all_packages:
        name = package["name"]
        logger.info("Processing %s...", name)
        lib = {
            "name": name,
            "description": package.get("description", None),
            "version": package.get("version", None),
            "homepage": package.get("homepage", None),
            "keywords": package.get("keywords", None),
            "assets": {},
        }

        # get assets from CDNjs API
        # (note that since 2022 it only returns the latest version, see T342519 and T431039)
        assets_url = (
            upstream_url
            + "/"
            + urllib.parse.quote(lib["name"])
            + "?fields=assets,versions"
        )
        with requests.get(assets_url) as resp:
            try:
                data = resp.json()
                for asset in data.get("assets", []):
                    lib["assets"][asset["version"]] = asset
            except (KeyError, ValueError):
                logger.exception("Failed to fetch assets using %s", assets_url)

        if lib["keywords"] is None:  # Found an example of this.
            lib["keywords"] = []

        libraries.append(lib)

    with open(
        os.path.join(outputdir, "index.html"), "w", encoding="utf8"
    ) as index_file:
        index_file.write(html.render({"libraries": libraries}))


if __name__ == "__main__":
    main()
