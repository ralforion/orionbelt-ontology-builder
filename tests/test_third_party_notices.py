# SPDX-FileCopyrightText: RALFORION d.o.o.
#
# SPDX-License-Identifier: BUSL-1.1

"""Every third-party work we redistribute ships its licence text.

The wheel carries a vendored copy of vis-network and seven third-party
vocabularies. Redistributing them means carrying their terms, and the terms are
no use to a recipient if they stay on the developer's disk: these assertions are
about what the *package* contains, not about what is in the repository.

The gap this guards was real. Tom Select shipped under Apache-2.0 with no licence
file anywhere until the dead-vendored-libs cleanup removed it, and the sample
ontologies shipped with no terms at all while gist and gUFO, alone, carried
theirs.
"""

import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
PKG = REPO / "orionbelt_ontology_builder"
NOTICES = REPO / "THIRD_PARTY_NOTICES.md"

#: Licence texts that must be present and non-empty, and the marker that shows
#: the file is the licence rather than a stub.
LICENCES = {
    "MIT-vis-network.txt": "The MIT License",
    "CC-BY-1.0.txt": "Creative Commons",
    "CC-BY-3.0.txt": "Creative Commons",
    "W3C-Document-License.txt": "W3C Document License",
    "Apache-2.0-skohub-shapes.txt": "Apache License",
}

#: Third-party files that ship, mapped to how the notices refer to them and the
#: licence they are attributed to. The reference is given rather than derived
#: from the filename because gist ships four files under one glob entry, and
#: spelling all four out in the notices would be noise.
BUNDLED = {
    "samples/foaf.rdf": ("foaf.rdf", "CC BY 1.0"),
    "samples/goodrelations.owl": ("goodrelations.owl", "CC BY 3.0"),
    "samples/pizza.owl": ("pizza.owl", "CC BY 3.0"),
    "samples/prov-o.ttl": ("prov-o.ttl", "W3C Document License"),
    "samples/wine.owl": ("wine.owl", "W3C Document License"),
    "samples/gist/gistCore14.1.0.ttl": ("samples/gist/", "CC BY 4.0"),
    "samples/gufo/gufo.ttl": ("gufo.ttl", "CC BY 4.0"),
    "lib/graph_viewer/vis-network.min.js": ("vis-network.min.js", "MIT"),
    "shapes/skos/skos.shacl.ttl": ("shapes/skos/", "Apache-2.0"),
    "shapes/skos/skos.bestPractice.shacl.ttl": ("shapes/skos/", "Apache-2.0"),
}


def test_every_licence_text_is_present():
    for name, marker in LICENCES.items():
        path = PKG / "licenses" / name
        assert path.is_file(), f"{name} is missing"
        assert marker in path.read_text(encoding="utf-8"), (
            f"{name} is not the licence text"
        )


def test_gist_and_gufo_keep_their_own_licence_files():
    """Those two carry their text beside the data, which is where a reader of
    the sample looks first. Kept that way rather than moved into licenses/."""
    for vocab in ("gist", "gufo"):
        assert (PKG / "samples" / vocab / "LICENSE-CC-BY-4.0.txt").is_file()


def test_every_bundled_third_party_file_is_accounted_for():
    """A file shipped but not named in the notices is one being redistributed
    with no stated terms, which is the thing this whole exercise was about."""
    notices = NOTICES.read_text(encoding="utf-8")
    for rel, (reference, licence) in BUNDLED.items():
        assert (PKG / rel).is_file(), f"{rel} is gone; update the notices too"
        assert reference in notices, (
            f"{rel} ships but is not named in THIRD_PARTY_NOTICES.md"
        )
        assert licence in notices, f"{licence} is not stated in THIRD_PARTY_NOTICES.md"


#: The notices' name for each licence, as the SPDX identifier REUSE.toml uses.
#: SPDX has none for the W3C Document License (2015); W3C-20150513 is the W3C
#: Software and Document License, a different text.
SPDX_IDS = {
    "CC BY 1.0": "CC-BY-1.0",
    "CC BY 3.0": "CC-BY-3.0",
    "CC BY 4.0": "CC-BY-4.0",
    "W3C Document License": "LicenseRef-W3C-Document-License-2015",
    "MIT": "MIT",
    "Apache-2.0": "Apache-2.0",
}


#: The copyright holders REUSE.toml must name for each third-party file, by
#: path from the repository root. A REUSE.toml table gives every file it
#: matches every holder it lists, so two works sharing a table would each be
#: credited with the other's authors. Licence texts two works share are
#: credited to the licence's author. Files named LICENSE* are not listed:
#: reuse skips them, as the REUSE specification says.
_P = PKG.name
_VIS = {"2011-2017 Almende B.V.", "2017-2019 visjs contributors"}
_SKOHUB = {"skohub-io contributors"}
_FOAF = {"2000-2014 Dan Brickley and Libby Miller"}
_PIZZA = (
    "Nick Drummond, Alan Rector, Matthew Horridge, Chris Wroe, "
    "Robert Stevens (University of Manchester)"
)
_GUFO = "2020 João Paulo A. Almeida, Giancarlo Guizzardi, Tiago Sales, Ricardo Falbo"
_OXIGRAPH = {"2018 Oxigraph developers"}
HOLDERS = {
    f"{_P}/lib/graph_viewer/vis-network.min.js": _VIS,
    f"{_P}/licenses/MIT-vis-network.txt": _VIS,
    f"{_P}/shapes/skos/skos.shacl.ttl": _SKOHUB,
    f"{_P}/shapes/skos/skos.bestPractice.shacl.ttl": _SKOHUB,
    f"{_P}/licenses/Apache-2.0-skohub-shapes.txt": _SKOHUB,
    f"{_P}/samples/foaf.rdf": _FOAF,
    f"{_P}/licenses/CC-BY-1.0.txt": _FOAF,
    f"{_P}/samples/goodrelations.owl": {"Martin Hepp"},
    f"{_P}/samples/pizza.owl": {_PIZZA},
    f"{_P}/licenses/CC-BY-3.0.txt": {"Creative Commons Corporation"},
    f"{_P}/samples/prov-o.ttl": {"2011-2013 W3C (MIT, ERCIM, Keio, Beihang)"},
    f"{_P}/samples/wine.owl": {"2004 W3C (MIT, ERCIM, Keio)"},
    f"{_P}/licenses/W3C-Document-License.txt": {"2015 W3C (MIT, ERCIM, Keio, Beihang)"},
    f"{_P}/samples/gist/gistCore14.1.0.ttl": {"Semantic Arts"},
    f"{_P}/samples/gufo/gufo.ttl": {_GUFO},
    "docker/licenses/pyoxigraph-LICENSE-APACHE.txt": _OXIGRAPH,
    "docker/licenses/pyoxigraph-LICENSE-MIT.txt": _OXIGRAPH,
    "docker/licenses/streamlit-Apache-2.0.txt": {
        "Streamlit Inc. (2018-2022) Snowflake Inc. (2022-2026)"
    },
}


@pytest.fixture(scope="module")
def reuse_report() -> dict[str, tuple[set[str], set[str]]]:
    """Each file's licences and copyright holders, as `reuse spdx` reports them."""
    report = subprocess.run(
        [sys.executable, "-m", "reuse", "spdx"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    found: dict[str, tuple[set[str], set[str]]] = {}
    for block in report.split("\n\n"):
        name = re.search(r"^FileName: \./(.+)$", block, re.MULTILINE)
        if name:
            licences = set(
                re.findall(r"^LicenseInfoInFile: (.+)$", block, re.MULTILINE)
            )
            text = re.search(
                r"^FileCopyrightText: <text>(.*?)</text>",
                block,
                re.DOTALL | re.MULTILINE,
            )
            holders = set(
                re.findall(r"SPDX-FileCopyrightText: (.+)", text[1] if text else "")
            )
            found[name[1]] = (licences, holders)
    return found


def test_reuse_gives_every_bundled_file_the_licence_the_notices_name(reuse_report):
    """REUSE.toml labels every file without a header BUSL-1.1 unless a later
    table says otherwise, so a third-party file its tables miss passes
    `reuse lint` as our own work. The notices know which files are not."""
    for rel, (_, licence) in BUNDLED.items():
        path = f"{PKG.name}/{rel}"
        licences = reuse_report.get(path, (None, None))[0]
        assert licences == {SPDX_IDS[licence]}, (
            f"REUSE gives {path} {licences}; the notices say {licence}"
        )


def test_reuse_credits_each_third_party_file_to_its_own_authors(reuse_report):
    """Every holder a file is credited to is one of its own, and none is missing."""
    missing = {f"{PKG.name}/{rel}" for rel in BUNDLED} - HOLDERS.keys()
    assert not missing, f"no expected copyright holders for {sorted(missing)}"
    for path, holders in HOLDERS.items():
        found = reuse_report.get(path, (None, None))[1]
        assert found == holders, f"REUSE credits {path} to {found}, not {holders}"


def test_the_notices_name_every_logo_file(reuse_report):
    """The logos ship in the wheel and the image on terms of their own, not
    BUSL-1.1, so the notices say which files those terms cover."""
    notices = NOTICES.read_text(encoding="utf-8")
    logos = [
        path
        for path, (licences, _) in reuse_report.items()
        if licences == {"LicenseRef-RALFORION-Logo"}
    ]
    assert logos, "REUSE labels no file LicenseRef-RALFORION-Logo"
    for path in logos:
        assert f"`{path}`" in notices, f"{path} is a logo the notices do not name"


def _build_wheel(out_dir: Path) -> Path | None:
    """Build a wheel into ``out_dir``, or None when no builder is available.

    Takes about half a second. Worth it: the thing being asserted is what the
    *artifact* contains, and every cheaper proxy for that has already been wrong
    once. MANIFEST.in governs the sdist only, so listing the notices there left
    the wheel without them while a config-reading test stayed green.
    """
    for argv in (
        ["uv", "build", "--wheel", "--out-dir", str(out_dir)],
        [sys.executable, "-m", "build", "--wheel", "--outdir", str(out_dir)],
    ):
        try:
            done = subprocess.run(
                argv, cwd=REPO, capture_output=True, timeout=300, check=False
            )
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
        if done.returncode == 0:
            wheels = list(out_dir.glob("*.whl"))
            if wheels:
                return wheels[0]
    return None


@pytest.fixture(scope="module")
def wheel_names(tmp_path_factory) -> list[str]:
    wheel = _build_wheel(tmp_path_factory.mktemp("dist"))
    if wheel is None:
        pytest.skip("no wheel builder available (uv or build)")
    with zipfile.ZipFile(wheel) as zf:
        return zf.namelist()


def test_the_project_declares_the_right_spdx_licence(wheel_names, tmp_path_factory):
    """BUSL-1.1 is the Business Source License 1.1. BSL-1.0 is the Boost Software
    License, and BSL-1.1 is not an SPDX identifier at all, so the value this used
    to carry named nothing while looking like it named Boost. Asserted on the
    built metadata rather than on pyproject.toml, because what a consumer reads
    is the METADATA."""
    wheel = next(iter(tmp_path_factory.getbasetemp().glob("**/*.whl")))
    with zipfile.ZipFile(wheel) as zf:
        meta = zf.read(
            next(n for n in zf.namelist() if n.endswith("METADATA"))
        ).decode()
    # Our own files under other terms ship in the wheel too (the quality
    # policy, two SKOS samples, the logos), and the expression describes the
    # archive, so it names their terms as well.
    assert (
        "License-Expression: BUSL-1.1 AND Apache-2.0 AND CC-BY-4.0 "
        "AND LicenseRef-RALFORION-Logo\n"
    ) in meta, (
        "the wheel's SPDX expression does not name every licence of our own files"
    )
    assert "Classifier: License ::" not in meta, (
        "a License classifier alongside a PEP 639 expression is rejected by PyPI"
    )


def test_the_notices_reach_the_wheel(wheel_names):
    """The licence texts inside the package point at THIRD_PARTY_NOTICES.md for
    the map from file to licence. Shipping them without it leaves that pointer
    dangling for anyone who installs the wheel, which is everyone."""
    assert any(n.endswith("THIRD_PARTY_NOTICES.md") for n in wheel_names), (
        "THIRD_PARTY_NOTICES.md is not in the wheel"
    )


#: Our own files licensed for reuse in other work, by path from the repository
#: root, with the SPDX identifier their header states.
REUSABLE = {
    "orionbelt_ontology_builder/shapes/quality-policy.ttl": "Apache-2.0",
    "orionbelt_ontology_builder/samples/skos-showcase.ttl": "CC-BY-4.0",
    "orionbelt_ontology_builder/samples/geography-thesaurus.ttl": "CC-BY-4.0",
}


def test_the_files_meant_for_reuse_carry_their_own_licence(reuse_report):
    """The quality policy runs in any SHACL engine and the two SKOS samples are
    the ones to copy from, so they are licensed for that: the header in each
    file states it, where a copy taken out of the repository keeps it."""
    for path, spdx in REUSABLE.items():
        assert reuse_report.get(path) == ({spdx}, {"RALFORION d.o.o."}), (
            f"REUSE gives {path} {reuse_report.get(path)}, not {spdx}"
        )
        head = (REPO / path).read_text(encoding="utf-8").splitlines()[:3]
        # In two parts, so that `reuse lint` does not read it as this file's tag.
        tag = "SPDX-License-" + f"Identifier: {spdx}"
        assert f"# {tag}" in head, f"{path} has no header"


def test_the_notices_and_the_readme_name_the_files_meant_for_reuse():
    notices = NOTICES.read_text(encoding="utf-8")
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    for path in REUSABLE:
        assert f"`{path}`" in notices, f"the notices do not name {path}"
        assert f"({path})" in readme, f"the README does not link {path}"


def test_the_texts_for_the_files_meant_for_reuse_reach_the_wheel(wheel_names):
    for spdx in set(REUSABLE.values()):
        assert any(n.endswith(f"licenses/LICENSES/{spdx}.txt") for n in wheel_names), (
            f"the {spdx} text is not in the wheel"
        )


def test_the_logo_terms_reach_the_wheel(wheel_names):
    """The wheel ships the logos (assets/, favicon.png), which are not under
    BUSL-1.1. Someone who installs from PyPI never sees the repository's
    LICENSES/, so the text that says what they may do with them comes along."""
    assert any(
        n.endswith("licenses/LICENSES/LicenseRef-RALFORION-Logo.txt")
        for n in wheel_names
    ), "the logo terms are not in the wheel"


def test_every_licence_text_reaches_the_wheel(wheel_names):
    for name in LICENCES:
        assert any(n.endswith(f"licenses/{name}") for n in wheel_names), (
            f"{name} is not in the wheel"
        )
    for vocab in ("gist", "gufo"):
        assert any(
            n.endswith(f"samples/{vocab}/LICENSE-CC-BY-4.0.txt") for n in wheel_names
        ), f"{vocab}'s licence is not in the wheel"


#: The runtime distributions whose wheels ship no licence file, mapped to the
#: texts the image carries for them and the marker that shows each is the real
#: licence.
IMAGE_LICENCES = {
    "streamlit": {"streamlit-Apache-2.0.txt": "TERMS AND CONDITIONS"},
    "pyoxigraph": {
        "pyoxigraph-LICENSE-MIT.txt": "Permission is hereby granted",
        "pyoxigraph-LICENSE-APACHE.txt": "TERMS AND CONDITIONS",
        "pyoxigraph-THIRD-PARTY.txt": "LZ4 Library",
    },
}

#: A crate's source directory as Rust keeps it in a compiled module, for panic
#: messages: ``.../registry/src/index.crates.io-<hash>/<name>-<version>/``.
_EMBEDDED_CRATE = re.compile(
    rb"registry[/\\]src[/\\][^/\\]+[/\\]"
    rb"([A-Za-z0-9_.-]+?)-(\d+\.\d+\.\d+[0-9A-Za-z.+-]*)[/\\]"
)


def test_the_image_carries_the_licences_pip_does_not():
    """The container image redistributes the whole dependency tree, and almost
    all of it carries its own terms into site-packages. The streamlit and
    pyoxigraph wheels do not: their dist-info has no licence file, so the texts
    have to be put in by hand.

    A file assertion rather than an image one. Building the image takes minutes
    and needs a daemon, so this checks that the text exists, is the real Apache
    licence, and that the Dockerfile copies the directory holding it. What the
    built image contains is verified by the Docker workflow's smoke test, not
    here.
    """
    for dist, texts in IMAGE_LICENCES.items():
        for name, marker in texts.items():
            text = REPO / "docker" / "licenses" / name
            assert text.is_file(), f"{dist}'s licence text {name} is missing"
            assert marker in text.read_text(encoding="utf-8"), (
                f"{name} is not the licence it is named for"
            )
    assert "COPY docker/licenses/" in (REPO / "Dockerfile").read_text(
        encoding="utf-8"
    ), "the image does not copy the licence directory in"


def test_the_pyoxigraph_notices_cover_the_installed_module():
    """pyoxigraph's module is compiled from about 200 Rust crates and from
    RocksDB and LZ4, and its wheel carries none of their terms; the image does,
    in a file generated from Oxigraph's lockfile and submodules.

    Two checks tie that file to what is installed: it names the installed
    version, and it lists every crate whose source path the compiled module
    embeds. An upgrade of pyoxigraph fails both until the file is generated
    again. The second is the stronger check, since it reads the binary itself,
    but not a complete one: a crate that leaves no path behind is not seen.
    """
    from importlib import metadata

    regenerate = "run scripts/generate_pyoxigraph_licenses.py"
    dist = metadata.distribution("pyoxigraph")
    text = (REPO / "docker" / "licenses" / "pyoxigraph-THIRD-PARTY.txt").read_text(
        encoding="utf-8"
    )
    assert text.startswith(f"Third-party licences in pyoxigraph {dist.version}\n"), (
        f"the file is not for pyoxigraph {dist.version}; {regenerate}"
    )
    (module,) = [f for f in dist.files or [] if f.suffix in (".so", ".pyd")]
    embedded = {
        (name.decode(), version.decode())
        for name, version in _EMBEDDED_CRATE.findall(
            Path(str(module.locate())).read_bytes()
        )
    }
    assert len(embedded) > 20, "the module names too few crates to check against"
    listed = set(re.findall(r"^- (\S+) (\S+)$", text, re.MULTILINE))
    missing = sorted(f"{name} {version}" for name, version in embedded - listed)
    assert not missing, f"compiled in but not listed: {missing}; {regenerate}"


def _runtime_distributions() -> set[str]:
    """The installed distributions the app needs at run time: its own
    requirements, followed through theirs, without extras."""
    from importlib import metadata

    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name

    seen: set[str] = set()
    pending = ["orionbelt-ontology-builder"]
    while pending:
        name = pending.pop()
        try:
            requirements = metadata.requires(name) or []
        except metadata.PackageNotFoundError:
            continue  # not for this platform, as watchdog is not on macOS
        for line in requirements:
            requirement = Requirement(line)
            if requirement.marker and not requirement.marker.evaluate({"extra": ""}):
                continue
            dist = canonicalize_name(requirement.name)
            if dist not in seen:
                seen.add(dist)
                pending.append(dist)
    return seen


def test_every_runtime_dependency_without_a_licence_file_is_covered():
    """A new dependency whose wheel ships no licence text has to be added to
    docker/licenses, or the image redistributes it without its terms.
    pyoxigraph was the second such wheel, and nothing but a hand check caught
    it."""
    from importlib import metadata

    unlicensed = set()
    for dist in _runtime_distributions():
        try:
            files = metadata.distribution(dist).files or []
        except metadata.PackageNotFoundError:
            continue
        if not any(
            ".dist-info/" in str(f)
            and any(w in f.name.lower() for w in ("licen", "copying", "notice"))
            for f in files
        ):
            unlicensed.add(dist)
    assert unlicensed == set(IMAGE_LICENCES), (
        "the runtime distributions without a licence file are "
        f"{sorted(unlicensed)}; carry their texts in docker/licenses"
    )


def test_the_notices_do_not_claim_dependencies_are_unshipped():
    """They are, in the image, which is pushed on every version tag. Saying
    otherwise in the file whose job is accuracy was the error this fixes."""
    notices = NOTICES.read_text(encoding="utf-8")
    assert "container image is a different distribution" in notices
    assert "They are not redistributed here" not in notices


def test_every_covered_file_reaches_the_wheel(wheel_names):
    """A licence carried for a file that no longer ships is stale; a file that
    ships without one is the problem this guards."""
    for rel in BUNDLED:
        assert any(n.endswith(rel) for n in wheel_names), f"{rel} is not in the wheel"
