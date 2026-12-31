# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""A MkDocs hook: the docs site gets the one palette, the fonts, the icon and a link preview.

``webapp/shared/theme.css``, its fonts and ``icon.svg`` are added to the docs build as
``assets/capricorn/``, so the docs read the same theme as every other page, and a
local build looks like the public one (as ``make chords`` writes the theme into the
chord reference). ``docs/stylesheets/capricorn.css`` gives Material's settings its
colors and fonts. Every page gets the ``og:`` tags the site's pages have, which Material
writes only with its social plugin.
"""

import html
import re
from pathlib import Path
from urllib.parse import urljoin

from mkdocs.structure.files import File

SHARED = Path(__file__).resolve().parents[1] / "webapp" / "shared"
INTO = "assets/capricorn"
# The home page's picture (site/assets/previews/, 1200 by 630), beside the docs on the site.
PICTURE = "../assets/previews/home.png"


def on_files(files, config):
    """Add the theme, every font file beside it as theme.css expects them, and the icon."""
    theme = [SHARED / "theme.css", SHARED / "icon.svg", *sorted((SHARED / "fonts").iterdir())]
    for path in theme:
        uri = f"{INTO}/{path.relative_to(SHARED).as_posix()}"
        files.append(File.generated(config, uri, abs_src_path=str(path)))
    return files


def on_post_page(output, page, config):
    """A page shared anywhere shows its title, its description and the home page's picture.

    The preview repeats what the page's head says, so the two can't disagree."""
    head = output.split("</head>", 1)[0]
    tags = {
        "og:type": "website",
        "og:site_name": "Capricorn",
        "og:title": re.search(r"<title>(.*?)</title>", head).group(1),
        "og:description": re.search(r'<meta name="description" content="([^"]*)"', head).group(1),
        "og:url": html.escape(page.canonical_url),
        "og:image": urljoin(config.site_url, PICTURE),
        "og:image:width": "1200",
        "og:image:height": "630",
        "og:image:alt": "Capricorn: make chord progressions and grooves in your browser",
    }
    preview = "".join(f'<meta property="{key}" content="{value}">\n' for key, value in tags.items())
    preview += '<meta name="twitter:card" content="summary_large_image">\n'
    return output.replace("</head>", preview + "</head>", 1)
